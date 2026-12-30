# Skill gotchas

- references/platform-ps1.md — Give dumpsxiso both `-x` and `-s` even for a temporary verification dump. Otherwise it writes a layout XML in the repository root.
- references/emulator-qa.md — Pass an absolute forward-slash path to PCSX-Redux Lua's `io.open` for the viewer TSV. The emulator's working directory differs from the repo root.

One line each: the reference file it belongs in, then the fact.

- references/pipeline.md §Extract — On Windows the template's `*.bin` also ignores directories like `script/LONE.BIN/`. Check the tracked JSON count and unignore the specific directories.
- references/platform-ps1.md — Pandora Box GRP names can repeat with different payloads (`SIGRAPH.GRP/ICON003.DIV`) and can contain CP932. Preserve directory order with `disc.members`.

- references/emulator-qa.md §PCSX-Redux: with every shared emulator slot taken, `emu.py --selfcheck` queues once per run (4 runs here) and took over 10 minutes, almost all of it waiting: start it in the background.
- references/emulator-qa.md §Hooks: in PCSX-Redux `L.on_exec`, writing `PCSX.getRegisters().pc` does not skip a `jal`; patch the `jal` word in RAM (e.g. `addiu $v0, $zero, val`) + `PCSX.invalidateCache()` and restore the original word after it executes.
