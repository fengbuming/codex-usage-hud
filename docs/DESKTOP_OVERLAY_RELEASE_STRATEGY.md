# Desktop Overlay Release Strategy

## Current Decision

The main HUD remains renderer-only. Windows installers use the bundled Rust
helper for desktop work bubbles by default. PySide6 is available through the
desktop-overlay extra in source and pip installations.

### Windows

- Official release artifact remains the Windows installer:
  `codex-usage-hud-vX.Y.Z-windows-x64-setup.exe`
- `tools/build_exe.py` compiles the Rust helper with Cargo and embeds it in
  the executable used by the installer. Default builds exclude PySide6 and
  shiboken6.
- Use `tools/build_exe.py --include-qt` to also bundle PySide6 Essentials,
  then `tools/build_installer.py --skip-exe-build` to package that executable.
- A Windows build with the Rust helper and without Qt uses Rust when older
  settings select PySide6. A Qt-enabled build honors an explicit PySide6 choice.
- Source users can build the Rust helper with
  `cargo build --locked --release --manifest-path tools/rust_work_overlay/Cargo.toml`.
  Source and pip users can install `codex-usage-hud[desktop-overlay]` and
  select PySide6 in the HUD settings.

### macOS

- There is currently **no** official macOS installer or auto-update path.
- macOS support is limited to source / pip environments.
- Code-level compatibility is gated by GitHub Actions `macOS Smoke`.
- Real desktop interaction is still pending future real-device verification.

## Validated State

As of 2026-06-27:

- GitHub Actions run `28283179999` passed on `macos-latest`.
- The run verified:
  - `python -m pip install -e ".[desktop-overlay]"`
  - lazy `import codex_usage_hud.cli`
  - `python -m compileall -q src tests tools`
  - task-related pytest coverage

This is sufficient to claim macOS code-level support for:

- installability
- importability
- smoke-test execution

It is **not** sufficient to claim:

- overlay z-order correctness
- click-to-activate behavior on a real macOS desktop
- helper cleanup under real interactive use

## Release Matrix

| Surface | Current status | PySide6 bundled by default | Notes |
|---|---|---:|---|
| Windows installer | supported | no | bundled Rust helper |
| Windows source / pip | supported | optional | build the Rust helper in a source checkout or select PySide6 after installing the extra |
| macOS source / pip | limited | optional | gated by CI smoke, not by real-device validation |
| macOS installer | not supported | n/a | intentionally deferred |

## Required Gates

### For ordinary releases

- `python -m pytest`
- `python -m compileall -q src tools tests`
- `python tools/pre_release_check.py`

### For releases that touch renderer / overlay / platform import boundaries

- latest `macOS Smoke` workflow is green
- Windows manual overlay verification remains green if desktop bubbles changed
- docs continue to state that macOS desktop interaction is not yet real-device validated

## Deferred Decisions

These are intentionally not decided in the current round:

1. Ship a macOS app bundle, installer, signing, or auto-update flow.
2. Treat macOS desktop bubbles as officially validated after real-device testing.
