"""One-command check (the pre-commit hook runs this): every test module in tests/, a few at a time, each in its own
process. Exit 1 if any fails. A test that writes files must use its own folder under work/, as modules run together."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKERS = 6  # one per module today; the machine is shared, so keep it well under its 16 threads


def run(args):
    r = subprocess.run([sys.executable, "-X", "utf8", *args], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return args, r.returncode, r.stdout + r.stderr


def main():
    jobs = [["-m", "unittest", f"tests.{p.stem}"] for p in sorted((ROOT / "tests").glob("test_*.py"))]
    if not jobs:
        sys.exit("no tests found in tests/")
    failed = 0
    with ThreadPoolExecutor(WORKERS) as pool:
        for args, code, out in pool.map(run, jobs):
            print(f"{'FAIL' if code else 'ok  '} {' '.join(args)}")
            if code:
                failed += 1
                print(out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
