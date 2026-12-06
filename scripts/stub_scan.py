"""
scripts/stub_scan.py -- Scans HTML templates and JS files for fake showToast-only buttons/handlers.
Exits 0 with STUB_COUNT=0 if clean, or exits 1 listing remaining stubs.
"""
import glob
import re
import sys


def main() -> int:
    stubs = []
    files = sorted(
        glob.glob("src/templates/**/*.html", recursive=True)
        + glob.glob("src/static/js/**/*.js", recursive=True)
    )
    for f in files:
        text = open(f, encoding="utf-8").read()
        for ln, line in enumerate(text.splitlines(), 1):
            if 'onclick=' in line and 'showToast(' in line.split('onclick=')[1][:140]:
                stubs.append(f"INLINE {f}:{ln}: {line.strip()[:120]}")
        if f.endswith(".js"):
            for m in re.finditer(
                r'(?:window\.([A-Za-z0-9_]+)\s*=\s*(?:async\s+)?function[^\{]*|function\s+([A-Za-z0-9_]+)\s*\([^)]*\))\s*\{([^{}]{1,350})\}',
                text,
            ):
                name = m.group(1) or m.group(2)
                body = m.group(3).strip()
                if (
                    "showToast(" in body
                    and "fetch(" not in body
                    and "api." not in body
                    and "openConfirmModal" not in body
                    and "hmsOpenQuickFormModal" not in body
                    and "print" not in body.lower()
                    and "style.display" not in body
                ):
                    ln = text[: m.start()].count("\n") + 1
                    stubs.append(f"FUNC {f}:{ln} {name}: {body[:120]}")

    print(f"STUB_COUNT={len(stubs)}")
    for s in stubs:
        print(" ", s)
    return 1 if stubs else 0


if __name__ == "__main__":
    sys.exit(main())
