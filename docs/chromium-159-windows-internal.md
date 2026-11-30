# Chromium159 Windows internal qualification

Target Chromium159.0.8154.13, product0.7.0, x64. The unsigned installer is for
internal testing only. Auto-update remains enabled at the permanent production
HTTPS/CUP endpoint. No release publication or updater catalog promotion is
allowed before the owner merges the reviewed source and driver PRs.

The Windows native patch is ported from the qualified158 source at
`eed6438f9cbfa4bfc7fe239f2f146581b5fef5c4`. It preserves the permanent browser,
updater, COM and mutex identities. The159 DevTools optional initiator and stock
security policy remain in place. macOS inputs and completed DMGs are separate.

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

Local preflight: all11 patches check in order against pristine159; MIDL
normalization and patch regression tests pass. Paid VM creation waits for the
independent reviewer. Runtime results and artifact hashes will be added after
Windows execution; no build or runtime pass is claimed by these source checks.
