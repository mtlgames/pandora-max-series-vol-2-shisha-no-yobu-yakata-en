# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- references/emulator-qa.md §PCSX-Redux: with every shared emulator slot taken, `emu.py --selfcheck` queues once per run (4 runs here) and took over 10 minutes, almost all of it waiting: start it in the background.
