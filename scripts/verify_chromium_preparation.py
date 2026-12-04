#!/usr/bin/env python3
"""Read-only proof that interrupted native preparation contains only reviewed branding."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from apply_chromium_patches import check_branding_asset_paths
from chromium_git import git_environment

STOCK = 'third_party/devtools-frontend/src.chromium-original'
FRONTEND = 'third_party/devtools-frontend/src'


def git(root,*args,check=True):
    return subprocess.run(['git','-C',str(root),*args],env=git_environment(),capture_output=True,check=check)


def verify(source,frontend,family,revision):
    if not re.fullmatch(r'\d+\.\d+\.\d+\.\d+',family) or not re.fullmatch('[a-f0-9]{40}',revision):raise RuntimeError('Invalid reviewed preparation inputs')
    source=source.resolve()
    actual=git(source,'rev-parse','HEAD').stdout.decode().strip()
    if actual!=revision:raise RuntimeError('Native revision differs from the reviewed upstream tag')
    deps=git(source,'show','HEAD:DEPS').stdout.decode()
    match=re.search(r"'devtools_frontend_revision': '([a-f0-9]{40})'",deps)
    stock=source/STOCK;fork=source/FRONTEND
    if not match or stock.is_symlink() or not stock.resolve().is_relative_to(source):raise RuntimeError('Invalid saved stock frontend')
    stock_revision=git(stock,'rev-parse','HEAD').stdout.decode().strip()
    if stock_revision!=match[1] or git(stock,'diff','--no-ext-diff','--no-textconv','HEAD').stdout or git(stock,'ls-files','--others','--exclude-standard','-z').stdout:
        raise RuntimeError('Saved stock frontend revision or tracked files changed')
    if fork.is_symlink() or not fork.resolve().is_relative_to(source):raise RuntimeError('Invalid replacement frontend')
    old_frontend=git(fork,'rev-parse','HEAD').stdout.decode().strip()
    if git(fork,'status','--porcelain').stdout:raise RuntimeError('Interrupted replacement frontend contains source changes')
    link=fork/'third_party/esbuild'
    if os.path.lexists(link) and (link.resolve()!=(stock/'third_party/esbuild').resolve() or not link.is_dir()):
        raise RuntimeError('Interrupted esbuild path differs from saved stock tools')
    manifest=json.loads((frontend/'patches/chromium'/family/'branding-assets.json').read_text())
    assets={}
    for entry in manifest['files']:
        path=Path(entry['destination']);check_branding_asset_paths(path,Path(entry['source']))
        name=path.as_posix()
        if name in assets or not re.fullmatch('[a-f0-9]{64}',entry['sha256']):raise RuntimeError('Invalid reviewed branding manifest')
        assets[name]=entry['sha256']
    changed=set(git(source,'diff','--name-only','--no-ext-diff','--no-textconv','--ignore-submodules=all','-z','HEAD','--','.',':!components/resources/sample_credits.html').stdout.decode().strip('\0').split('\0'))-{''}
    untracked=set(git(source,'ls-files','--others','--exclude-standard','-z').stdout.decode().strip('\0').split('\0'))-{''}
    # These two nested repositories were verified above; they are not native deltas.
    untracked={name for name in untracked if not any(name.rstrip('/')==prefix or name.startswith(prefix+'/') for prefix in (STOCK,FRONTEND))}
    unexpected=(changed|untracked)-assets.keys()
    if unexpected:raise RuntimeError('Unreviewed native preparation changes: '+', '.join(sorted(unexpected)))
    copied=[]
    for name,expected in assets.items():
        path=source/name
        if path.is_symlink() or not path.resolve().is_relative_to((source/'chrome/app/theme').resolve()) or not path.resolve().is_relative_to(source):raise RuntimeError('Branding asset escapes native theme tree')
        original=git(source,'show','HEAD:'+name,check=False)
        baseline=hashlib.sha256(original.stdout).hexdigest() if original.returncode==0 else None
        if not path.exists():
            if baseline is not None:raise RuntimeError('Tracked branding asset was removed: '+name)
            continue
        actual_hash=hashlib.sha256(path.read_bytes()).hexdigest()
        if actual_hash==expected:copied.append(name)
        elif actual_hash!=baseline:raise RuntimeError('Unreviewed branding bytes: '+name)
        if name in changed|untracked and actual_hash!=expected:raise RuntimeError('Changed branding does not match reviewed bytes: '+name)
    return {'passed':True,'native_revision':revision,'stock_revision':stock_revision,
            'previous_frontend_revision':old_frontend,'copied_branding_paths':copied,
            'source_mutated':False}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--chromium-src',type=Path,required=True);p.add_argument('--frontend',type=Path,required=True)
    p.add_argument('--patch-series-version',required=True);p.add_argument('--chromium-revision',required=True)
    p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    result=verify(a.chromium_src,a.frontend,a.patch_series_version,a.chromium_revision)
    a.report.write_text(json.dumps(result,indent=2)+'\n');print('Verified interrupted pristine/branding-only native preparation')
