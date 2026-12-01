# Chromium 159 Windows internal qualification

Target Chromium159.0.8154.13, product0.7.0, x64. The unsigned installer is for
internal testing only. Auto-update remains enabled at the permanent production
HTTPS/CUP endpoint. No release publication or updater catalog promotion is
allowed before the owner merges the reviewed source and driver PRs.

The Windows native patch is ported from the qualified158 source at
`eed6438f9cbfa4bfc7fe239f2f146581b5fef5c4`. It preserves the permanent browser,
updater, COM and mutex identities. The159 DevTools optional initiator and stock
security policy remain in place. macOS inputs and completed DMGs are separate.

The fork intentionally has an empty historical tracing-IID cleanup list. Its
qualified 158 and 159 builds use the same Browser Operator tracing IID. The unused
copied Chromium legacy IID belongs to Chromium; putting it into the cleanup list
would remove that other product's machine-level COM/TypeLib registrations. Only
verified historical Browser Operator identities may be added to that list.

The shared build driver pins the upstream tag, frontend and helper revisions,
patch family, branding archive, GN configuration and trust roots. Its Windows
build stage compiles the browser, mini-installer and updater, verifies embedded
payload hashes, then retains an explicitly unsigned internal installer.
Installed qualification runs separately as a standard interactive desktop user;
batch/session0 success cannot qualify the app or COM updater.

Required desktop evidence: native AI toolbar opens, first-run Skip, panel close
and reopen, a nonblank screenshot, AI JavaScript/accessibility/screenshot tools,
0.7.0 native update entry opening About, privileged URL denials, installed updater
payload and registration hashes, real native HTTPS/CUP check, wake task and
startup registration. Evidence must match this exact engine, frontend SHA and
installer SHA before the shared driver marks the internal candidate passed.

A `noupdate` response proves a native update check, not a Windows upgrade install.
The current server has no promoted Windows update payload. Actual159 offer and
installation testing remains a separate gate. Windows Server desktop testing
also does not establish qualification on physical Windows10/11 hardware.

## December 1, 2026 qualification

The shared `build.py` driver completed the unsigned x64 build and imported the
actual desktop reports with `--resume --stage verify`. Its final state is
`qualification: passed-internal-unsigned` and
`publication: held-until-owner-merge`.

Built inputs:

| Input | Revision |
| --- | --- |
| Chromium 159.0.8154.13 | `4d790f9eb4c8abe65b8aaa3feba664e7c734ba56` |
| Browser Operator frontend | `8622018364731de469082647fb1fd5f857a032f8` |
| Shared build driver | `8307d6d948ab02bc666b95dfcc952c0f85b7bc4e` |
| Windows build helper | `2a23b3f35f0713b380cb81676271642439057e9a` |

Installer: `BrowserOperator-159.0.8154.13-x64-INTERNAL-UNSIGNED.exe`.
SHA-256: `9bfe9498cbe29487edb623d9274e21b6c989098cc99f88ca50df1a96638cab8f`.
The installed verifier explicitly checked Authenticode status `NotSigned`.

Windows Server 2022 x64, standard interactive user, session 2:

- All 12 branding/preparation tests, 11 native patches and 74 branding assets
  passed; MIDL normalization retained declaration/GUID checks.
- The early native AI/updater bridge compiled all 4,545 actions. The full browser,
  mini-installer and updater completed all 54,863 actions. Headless smoke and
  embedded/built updater payload hash comparisons passed.
- Per-user installation, engine 159.0.8154.13 and product 0.7.0 passed.
- Native UI Automation opened the AI toolbar, exercised welcome Skip, closed and
  reopened the panel. Its screenshot was also inspected visually.
- JavaScript execution, accessibility extraction and page screenshots passed.
- The panel's native update entry opened About; other privileged URLs remained
  blocked. About showed the branded Official Build and a real HTTPS/CUP
  `noupdate` result (`GoogleUpdate.UpgradeResult = 4`).
- The installed updater payload/registration hashes, enabled wake task and
  per-user startup registration passed.

The immutable desktop evidence archive has SHA-256
`1bef0fd21cc9670b7bd5a46df386f9ecbeebe07f62b78aca5f149ed056ac6033`.
The shared driver validated the source, recipe, installer and report hashes before
marking qualification passed. These notes were added after building; the built
frontend revision above remains the artifact's source identity.

Provider conversations were not exercised because the disposable profile had no
provider credentials. Windows upgrade installation and Windows 10/11 client
hardware qualification remain separate gates. No release or updater catalog
promotion was performed.

The separate158-to159 native upgrade qualification is being prepared in private
CI and Omaha companion PRs. The toolbar verifier now accepts an explicit
`-ExistingProfile` mode for testing the same profile after native Relaunch,
closing a restored panel before exercising open/close/reopen. Fresh-profile
qualification still requires welcome Skip. This changes only the verifier, not
the compiled application or its recorded source/installer identity. Actual
Windows upgrade installation remains pending; no release/promotion is authorized.
