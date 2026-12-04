from pathlib import Path
import hashlib
import json
import os
import subprocess
import tempfile
import unittest

from verify_chromium_preparation import verify,STOCK,FRONTEND
from chromium_git import git_environment


def command(root,*args):
    return subprocess.check_output(['git','-C',str(root),*args],env=git_environment())


def commit(root,*files):
    command(root,'add','--',*files)
    command(root,'-c','user.name=Test','-c','user.email=test@invalid','commit','-qm','fixture')
    return command(root,'rev-parse','HEAD').decode().strip()


class InterruptedPreparationTests(unittest.TestCase):
    def fixture(self,root):
        source=root/'native';source.mkdir();command(source,'init','-q')
        stock=source/STOCK;stock.mkdir(parents=True);command(stock,'init','-q')
        (stock/'tracked.txt').write_text('stock');stock_rev=commit(stock,'tracked.txt')
        fork=source/FRONTEND;fork.mkdir(parents=True);command(fork,'init','-q')
        (fork/'tracked.txt').write_text('fork');commit(fork,'tracked.txt')
        (source/'DEPS').write_text("'devtools_frontend_revision': '"+stock_rev+"',\n")
        asset=source/'chrome/app/theme/icon.ico';asset.parent.mkdir(parents=True);asset.write_bytes(b'upstream')
        (source/'native.cc').write_text('native')
        rev=commit(source,'DEPS','chrome/app/theme/icon.ico','native.cc')
        core=root/'core';family='159.0.8154.13';folder=core/'patches/chromium'/family;folder.mkdir(parents=True)
        (folder/'branding-assets.json').write_text(json.dumps({'files':[{'destination':'chrome/app/theme/icon.ico','source':'theme/icon.ico','sha256':hashlib.sha256(b'reviewed').hexdigest()}]}))
        return source,core,family,rev,asset

    def test_pristine_and_reviewed_branding_only_are_read_only(self):
        with tempfile.TemporaryDirectory() as name:
            args=self.fixture(Path(name));source,core,family,rev,asset=args
            self.assertTrue(verify(source,core,family,rev)['passed'])
            asset.write_bytes(b'reviewed');before=command(source,'diff','--binary')
            self.assertTrue(verify(source,core,family,rev)['passed'])
            self.assertEqual(before,command(source,'diff','--binary'))
            self.assertEqual(b'reviewed',asset.read_bytes())

    def test_unknown_tracked_or_untracked_changes_are_rejected(self):
        for kind in ('tracked','untracked'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as name:
                source,core,family,rev,asset=self.fixture(Path(name));asset.write_bytes(b'reviewed')
                path=source/('native.cc' if kind=='tracked' else 'unknown.cc');path.write_text('unknown')
                with self.assertRaisesRegex(RuntimeError,'Unreviewed native'):verify(source,core,family,rev)
                self.assertEqual('unknown',path.read_text())

    def test_untracked_stock_and_dangling_esbuild_are_rejected(self):
        for kind in ('stock','esbuild'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as name:
                source,core,family,rev,asset=self.fixture(Path(name))
                if kind=='stock':(source/STOCK/'unknown.txt').write_text('unknown')
                else:
                    path=source/FRONTEND/'third_party/esbuild';path.parent.mkdir(parents=True)
                    (source/FRONTEND/'.git/info/exclude').write_text('third_party/esbuild\n')
                    target=source/'missing'
                    if os.name=='nt':
                        # Junctions need no extra standard-user symlink right.
                        target.mkdir()
                        subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',
                            "$ErrorActionPreference='Stop'; New-Item -ItemType Junction -Path $env:BO_TEST_LINK -Target $env:BO_TEST_TARGET | Out-Null"],
                            env={**os.environ,'BO_TEST_LINK':str(path),'BO_TEST_TARGET':str(target)},check=True,capture_output=True,timeout=30)
                        target.rmdir()
                    else:path.symlink_to(target,target_is_directory=True)
                with self.assertRaises(RuntimeError):verify(source,core,family,rev)

    def test_unknown_asset_and_dirty_stock_are_rejected(self):
        for kind in ('asset','stock'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as name:
                source,core,family,rev,asset=self.fixture(Path(name))
                if kind=='asset':asset.write_bytes(b'unknown')
                else:(source/STOCK/'tracked.txt').write_text('unknown')
                with self.assertRaises(RuntimeError):verify(source,core,family,rev)


if __name__=='__main__':unittest.main()
