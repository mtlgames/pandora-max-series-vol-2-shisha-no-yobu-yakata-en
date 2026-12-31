"""Phase 8 box-centering and choice-box margin checks built on inkbox.py.

Verifies centred menu buttons/labels, centred choice/prompt boxes, and widened choice-box margins on raw cold-boot
frames from the English QA tour (`work/qa/tour/_raw/`).

Usage:
    python -X utf8 tools/inkbox_check.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import skill  # noqa: E402

sys.path.append(skill.SCRIPTS)
import inkbox  # noqa: E402
from sheet import read_png  # noqa: E402

RAW = ROOT / "work/qa/tour/_raw"

# (label, rel_path, rects, kwargs)
CENTRED_CHECKS = [
    (
        "title Continue wooden button",
        "title/f001665.png",
        [(114, 140, 92, 13)],
        dict(tol=2, diff=70, ink=(235, 235, 220)),
    ),
    (
        "options selected Volume label",
        "options/f001300.png",
        [(16, 78, 112, 20)],
        dict(tol=2, diff=60, ink=(240, 240, 240)),
    ),
    (
        "options unselected labels",
        "options/f001300.png",
        [
            (16, 14, 112, 20),   # Sound
            (16, 46, 112, 20),   # Vibration
            (16, 110, 112, 20),  # Text Speed
            (16, 142, 112, 20),  # Window
            (16, 174, 112, 20),  # Choice Color
            (16, 200, 112, 20),  # Exit
        ],
        dict(tol=4, diff=45, ink=(130, 130, 130)),
    ),
    (
        "minigame_menu Normal",
        "minigame_menu/f001215.png",
        [(108, 60, 96, 24)],
        dict(tol=2, diff=80, ink=(220, 220, 220)),
    ),
    (
        "minigame_menu Special",
        "minigame_menu/f001215.png",
        [(108, 108, 96, 28)],
        dict(tol=2, diff=45, ink=(130, 130, 130)),
    ),
    (
        "save_menu choice box centered on screen",
        "save_menu/f001200.png",
        [(0, 0, 320, 224)],
        dict(tol=2, vert=True, diff=15, bg=(0, 0, 0)),
    ),
    (
        "data_convert prompt box centered on screen",
        "data_convert/f001140.png",
        [(0, 50, 320, 80)],
        dict(tol=2, diff=15, bg=(0, 0, 0)),
    ),
]

# Left-aligned stone choice boxes: verify unclipped inner margins and vertical balance.
# (label, rel_path, rect, min_left, min_right, vtol, ink, diff)
CHOICE_MARGIN_CHECKS = [
    ("save_menu choice text", "save_menu/f001200.png", (78, 78, 164, 68), 4, 4, 4, (240, 240, 240), 60),
    ("ch1_dinner widened choice text", "ch1_dinner/f002025.png", (78, 88, 164, 48), 4, 4, 4, (240, 240, 240), 60),
]


def main() -> int:
    rc = 0
    for label, rel, rects, kw in CENTRED_CHECKS:
        p = RAW / rel
        if not p.exists():
            print(f"FAIL {label}: missing {p}")
            rc = 1
            continue
        print(f"[inkbox] {label} ({rel})")
        r = inkbox.check(str(p), rects, **kw)
        if r:
            print(f"FAIL {label}: inkbox exit {r}")
            rc = max(rc, r)

    for label, rel, rect, min_l, min_r, vtol, ink, diff in CHOICE_MARGIN_CHECKS:
        p = RAW / rel
        if not p.exists():
            print(f"FAIL {label}: missing {p}")
            rc = 1
            continue
        _, _, bpp, rows = read_png(str(p))
        m = inkbox.margins(rows, bpp, rect, diff=diff, ink=ink)
        if m is None:
            print(f"FAIL {label}: NO INK in {rect}")
            rc = 2
            continue
        left, right, top, bottom = m
        bad = left < min_l or right < min_r or abs(top - bottom) > vtol
        status = "FAIL" if bad else "ok"
        print(f"[{status}] {label} ({rel}) {rect}: left {left} right {right} top {top} bottom {bottom}")
        if bad:
            rc = max(rc, 1)

    if rc == 0:
        print(f"inkbox_check: ok ({len(CENTRED_CHECKS)} centred + {len(CHOICE_MARGIN_CHECKS)} choice-margin checks)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
