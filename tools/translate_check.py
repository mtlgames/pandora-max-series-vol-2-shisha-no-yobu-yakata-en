"""Phase 6 gate: exits 0 only when the script lint, every story chapter's verdict and every graphics redraw pass.

    python -X utf8 tools/translate_check.py

The chapter files are rebuilt first, so a line edited after its chapter's review makes that verdict stale.
The three checks don't depend on each other and run at the same time.
"""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "work/qa/story/manifest.tsv"
STORY = [("tools/batches.py", "chapters"),
         ("tools/skill.py", "qa_gate.py", "init", MANIFEST, "work/qa/story/chapters", "--glob", "*.txt"),
         ("tools/skill.py", "qa_gate.py", "check", MANIFEST, "work/qa/story/verdicts")]
CHECKS = {"script": [("tools/batches.py", "check")], "story": STORY, "graphics": [("tools/gfx.py", "check")]}


def run(steps):
    for step in steps:
        done = subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT, encoding="utf-8",
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if done.returncode:
            break
    return done.returncode, done.stdout


def main():
    failed = 0
    with ThreadPoolExecutor(len(CHECKS)) as pool:
        for name, (code, out) in zip(CHECKS, pool.map(run, CHECKS.values())):
            print(f"== {name}: {'FAIL' if code else 'ok'}")
            print("\n".join(out.strip().splitlines()[-40 if code else -1:]))
            failed |= bool(code)
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
