"""Review story chapters with the project's review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/story_review.py [CHAPTER ..] [--jobs 4]   every chapter without a current verdict, or those named

Rebuilds the chapter files and the manifest, runs docs/story-reviewer-brief.md on each through the skill's
review_agent.py, keeps the reports in work/review/story/ and records verdicts in work/qa/story/verdicts/.
"""
import argparse
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHAPTERS = ROOT / "work/qa/story/chapters"
VERDICTS = ROOT / "work/qa/story/verdicts"
REPORTS = ROOT / "work/review/story"
MANIFEST = "work/qa/story/manifest.tsv"


def tool(*args, **kw):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, encoding="utf-8",
                          capture_output=True, **kw)


def review(name, agent="codex"):
    report = REPORTS / f"{name}.md"
    prompt = (f"Read docs/story-reviewer-brief.md and follow it for the chapter file work/qa/story/chapters/{name}.txt. "
              "Return only the report as your final message.")
    if report.exists():
        report.replace(report.with_suffix(".prev.md"))
        prompt += (" This chapter was reviewed before and those findings were applied. Read every line again with the "
                   "same standard for Critical and Important. List a Minor only for something wrong (a grammar error, "
                   "a typo, a contradiction), not for a wording you would merely prefer.")
    run = tool("tools/skill.py", "review_agent.py", agent, "--out", report, "--timeout", 3000, input=prompt)
    if run.returncode or not report.exists():
        return f"{name}: FAILED {run.stderr[-300:]}"
    text = report.read_text(encoding="utf-8")
    done = tool("tools/skill.py", "qa_gate.py", "verdict", report, VERDICTS / f"{name}.tsv", "--polish", "docs/polish.md")
    word = text.split("### Assessment")[-1].strip()[:160].replace("\n", " ")
    return f"{name}: {word}" + (f" [verdict: {(done.stdout + done.stderr)[-200:]}]" if done.returncode else "")


FINDING = re.compile(r"^- `?([A-Z0-9]+(?:_[0-9A-Z]+)+)`?\s+-\s+(.*?)\s*-?\s*suggested EN:\s*(.*)$")


def fixes(names):
    """Write each report's suggested English to work/tl/fix_story_<chapter>.tsv, to be read and applied by hand."""
    for name in names or [p.stem for p in sorted(REPORTS.glob("*.md")) if not p.stem.endswith(".prev")]:
        rows, rest, level = {}, [], ""
        for line in (REPORTS / f"{name}.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("####"):
                level = line.split()[1]
            hit = FINDING.match(line)
            if hit:
                rows[hit[1]] = hit[3].strip().strip("`")
            elif line.startswith("- ") and line.strip("- .").lower() != "none":
                rest.append(f"  {level}: {line}")
        out = ROOT / f"work/tl/fix_story_{name}.tsv"
        out.write_text("".join(f"{key}\t{en}\n" for key, en in rows.items()), encoding="utf-8", newline="\n")
        print(f"{name}: {len(rows)} suggested lines -> {out.relative_to(ROOT)}")
        print("\n".join(rest), end="\n" if rest else "")


def tick(files):
    """Tick docs/polish.md notes on lines the applied fix files changed: pass only files written after those notes."""
    rows = {line.partition("\t")[0] for name in files
            for line in (ROOT / name).read_text(encoding="utf-8").splitlines()}
    path, done, out = ROOT / "docs/polish.md", 0, []
    for line in path.read_text(encoding="utf-8").splitlines():
        hit = FINDING.match(line.replace("- [ ] ", "- ", 1)) if line.startswith("- [ ] ") else None
        if hit and hit[1] in rows:
            line, done = line.replace("- [ ]", "- [x]", 1), done + 1
        out.append(line)
    path.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"{done} notes ticked, {sum(x.startswith('- [ ]') for x in out)} still open")


def main():
    ap =argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("chapters", nargs="*")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--agent", default="codex", help="review agent spec for review_agent.py")
    ap.add_argument("--fixes", action="store_true", help="no review: collect the reports' suggested lines")
    ap.add_argument("--tick", nargs="+", metavar="FIXFILE", help="no review: tick the polish notes these applied files fix")
    args = ap.parse_args()
    if args.tick:
        return tick(args.tick)
    if args.fixes:
        return fixes(args.chapters)
    for step in (("tools/batches.py", "chapters"),
                 ("tools/skill.py", "qa_gate.py", "init", MANIFEST, "work/qa/story/chapters", "--glob", "*.txt")):
        run = tool(*step)
        if run.returncode:
            sys.exit(run.stdout + run.stderr)
    REPORTS.mkdir(parents=True, exist_ok=True)
    VERDICTS.mkdir(parents=True, exist_ok=True)
    todo = args.chapters
    if not todo:
        listed = tool("tools/skill.py", "qa_gate.py", "todo", MANIFEST, VERDICTS, "--size", 1).stdout
        todo = [p.stem for p in sorted(CHAPTERS.glob("*.txt")) if p.stem in listed]
    print(f"{len(todo)} chapters to review", flush=True)
    with ThreadPoolExecutor(args.jobs) as pool:
        for line in pool.map(lambda n: review(n, args.agent), todo):
            print(line, flush=True)


if __name__ == "__main__":
    main()
