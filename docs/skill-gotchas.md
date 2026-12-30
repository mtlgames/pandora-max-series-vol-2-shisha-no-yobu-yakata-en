# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- references/emulator-qa.md §PCSX-Redux: with every shared emulator slot taken, `emu.py --selfcheck` queues once per run (4 runs here) and took over 10 minutes, almost all of it waiting: start it in the background.
- references/emulator-qa.md §Hooks: in PCSX-Redux `L.on_exec`, writing `PCSX.getRegisters().pc` does not skip a `jal`; patch the `jal` word in RAM (e.g. `addiu $v0, $zero, val`) + `PCSX.invalidateCache()` and restore the original word after it executes.
