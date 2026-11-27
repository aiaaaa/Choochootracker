# ChooChooTracker agent notes

## Personal branch targets

## Stock-first format rule (owner clarification, 2026-11-27)

- Use upstream instrument, insert and FX identifiers and maintained implementations.
  Put remaining personal experiments after the current upstream catalogue.
- Do not retain old personal implementations, controls or identifier overrides
  for saved-song compatibility. Find affected songs and preset files and migrate
  their contents to the new format, preserving verified originals for rollback.
  Adapt the experiments to upstream; do not adapt upstream around old experiments.
- For this update, the owner will handle browser-local saves later. Migrate the
  accessible handheld/local song files; do not claim inaccessible browser data
  was converted. Private libraries and song data remain outside public packages.


- Hard exclusion: Ableton Link (including Link Audio) must not be included in
  the personal fork or any personal build, including R36H and web. Do not vendor
  or fetch its SDK, compile/link its implementation, expose its controls, or
  package its runtime. This overrides the normal upstream-feature retention
  policy: when merging upstream, omit/remove Link and its build dependencies
  before building or deploying personal. Disabled-by-default is not sufficient.
  Keep `main` as the upstream mirror; apply this exclusion in personal integration.
  The owner explicitly excluded Link on 2026-10-15, citing project-specific
  licensing and no personal need for the feature. Do not assume an upstream
  licensing agreement covers this fork. Only a new explicit owner instruction
  may reopen this scope; upstream adoption or a license change alone does not.
- `main` remains the clean upstream mirror. `personal/r36h` is the shared source
  for both the device personal build (R36H) and the independently deployed web app.
- Integrate upstream/main updates into personal while retaining personal
  experiments. When upstream incorporates a feature, reconcile with its accepted
  implementation rather than retaining duplicate implementations. Do not reset
  personal to main or merge personal into main.
- Keep device and browser platform differences explicit and test both affected
  targets. A successful web deployment does not establish feature parity: record
  features that still need a browser port. Private songs/preset banks are user
  data, separate from source and public deployment assets.

## Builds

- Windows: run from `tracker` with MSYS2 UCRT64: `make -j4 windows`.
- From PowerShell, invoke MSYS2 Bash and escape the workspace spaces; set
  `HOME` and `TMPDIR` inside the workspace because the sandbox may block
  MSYS2's default locations:

  ```powershell
  & 'C:\msys64\usr\bin\bash.exe' -lc 'export PATH=/ucrt64/bin:/usr/bin; cd tracker; mkdir -p build/msys-home build/msys-tmp; export HOME="$(pwd)/build/msys-home"; export TMPDIR="$(pwd)/build/msys-tmp"; make -j4 windows'
  ```
- Windows releases must ship as a complete package: include the executable,
  required DLLs, and all runtime assets/dependencies, like the PortMaster
  package.
- PortMaster: use the existing WSL2 ARM64 toolchain: `make -j4 PortMaster`.
- For a PortMaster release, run `make -j4 -f Makefile.portmaster PortMaster-deploy`.
  It writes `releases/choochootracker.zip`; validate it with
  `unzip -t releases/choochootracker.zip`. Final releases still require a
  hardware check on the target console.
- Linux AppImage: run `make -j4 -f Makefile.linux appimage` from `tracker`.
  Writes `releases/ChooChooTracker-<date>-<version>-x86_64.AppImage`. See
  `docs/build-notes.md` for what it bundles and why.
- macOS (experimental): on a Mac, from `tracker`, run
  `bash platforms/macos/check-sdl2.sh --download`, then `make -j4 macOS-deploy`.
  This builds a self-contained universal Intel/Apple Silicon `.app` ZIP in
  `releases/`, ad-hoc signed but not notarized. `.github/workflows/macos.yml`
  validates it on both architectures and publishes on release publication or
  an explicit manual `release_tag`. See `docs/build-notes.md` for backfills.
- Linux tar.gz package: ALWAYS build with `make -j4 -f Makefile.linux
  linux-package` from `tracker` (not the bare `linux` target). It builds the
  app and packs `build/linux/ChooChooTracker-<date>-<version>-Linux-<arch>.tar.gz`
  with the launcher script, README, USER_MANUAL and licenses. The bare
  `make linux` target is for quick compile checks only.
- Web: Emscripten is already installed at `.tmp/emsdk`. Use PowerShell, not
  MSYS2 Bash. The SDK requires its bundled Python:

  ```powershell
  Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
  . .\.tmp\emsdk\emsdk_env.ps1
  $env:PATH += ';C:\msys64\usr\bin;C:\msys64\ucrt64\bin'
  $empy = $env:EMSDK_PYTHON -replace '\\','/'
  $empp = "$env:EMSDK/upstream/emscripten/em++.py"
  Set-Location tracker
  & 'C:\msys64\usr\bin\make.exe' -j8 -f Makefile.web web-deploy `
    'COMMON_CFLAGS=-std=c++17 -Wall -Os -DTEST' `
    "EMXX=$empy $empp"
  ```

- If web reports `clang++.exe: permission denied`, repair the execution
  permission/security block on `.tmp/emsdk/upstream/bin/clang++.exe`; do not
  install another Emscripten SDK.
- On `personal/r36h`, `web/dist/` is generated and ignored. Use
  `python3 tools/web_bundle.py build` with the existing Emscripten SDK activated.
  First build the pinned Lucky decoder for Wasm into `.tmp/mod-lucky-web`; the
  exact dependency command is in the deployment document.
  Do not commit bundles or push generated files to `main`. The Web action builds
  the exact personal commit and deploys through Vercel; see
  `docs/personal-web-deployment.md` for setup and validation.
- `docs/build-notes.md` is the canonical human-readable build reference; keep
  commands here synchronized with it.

## Verification and commits

- Run `make -f Makefile.test -j4` from `tracker` after engine changes.
- Before an alpha commit, update `docs/USER_MANUAL.md`. Never update in-app help.
- The worktree can contain user changes and deletions. Stage only files that
  belong to the current task; never include unrelated deletions in a commit.
