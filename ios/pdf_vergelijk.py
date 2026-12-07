# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The PDFs of the app for iPhone and iPad beside those of Docker (issue #74,
step 6f; .github/workflows/ios.yml). Needs poppler (pdftoppm, pdftotext,
pdffonts) and Pillow:

    python ios/pdf_vergelijk.py <thuis> <telefoon> <uit>

Per invoice: the pages, the letters, the text, and per page the share of
pixels that differ at 100 dpi (a pixel counts when its grey differs by more
than 40 of 255, so anti-aliasing at an edge doesn't; a page of another size
counts as different); and a picture side by side (home left, the
difference in red in the middle, the phone right), both at the same scale.
Exits 1 when any of it differs: a PDF of the phone keeps its look for good
(hard rule 2), so it must be the PDF of home.
"""

import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops


def pages(pdf: Path, folder: Path) -> list[Image.Image]:
    prefix = folder / pdf.stem
    subprocess.run(["pdftoppm", "-r", "100", "-png", str(pdf), str(prefix)], check=True)
    return [Image.open(p).convert("RGB") for p in sorted(folder.glob(f"{pdf.stem}-*.png"))]


def text(pdf: Path) -> str:
    return subprocess.run(
        ["pdftotext", "-layout", str(pdf), "-"], capture_output=True, text=True, check=True
    ).stdout


def fonts(pdf: Path) -> list[str]:
    out = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True).stdout
    return sorted({line.split()[0].split("+")[-1] for line in out.splitlines()[2:] if line})


def main(home: Path, phone: Path, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    different = []
    homes = sorted(home.glob("*.pdf"))
    if not homes:
        print(f"geen pdf's in {home}")  # noqa: T201
        return 1
    for a in homes:
        b = phone / a.name
        if not b.exists():
            print(f"{a.stem}: GEEN pdf van de telefoon")  # noqa: T201
            different.append(a.stem)
            continue
        with tempfile.TemporaryDirectory() as ta, tempfile.TemporaryDirectory() as tb:
            pa, pb = pages(a, Path(ta)), pages(b, Path(tb))
            diffs = []
            for n, (x, y) in enumerate(zip(pa, pb, strict=False), 1):
                if x.size != y.size:
                    diffs.append(1.0)
                    continue
                d = ImageChops.difference(x, y).convert("L").point(lambda v: 255 if v > 40 else 0)
                share = sum(d.histogram()[255:]) / (x.width * x.height)
                diffs.append(share)
                red = Image.new("RGB", x.size, "white")
                red.paste((220, 30, 30), mask=d)
                side = Image.new("RGB", (x.width * 3 + 20, x.height), (200, 200, 200))
                side.paste(x, (0, 0))
                side.paste(red, (x.width + 10, 0))
                side.paste(y, (x.width * 2 + 20, 0))
                side.save(out / f"{a.stem}-p{n}.png")
            same_text = text(a).split() == text(b).split()
            same = len(pa) == len(pb) and same_text and not any(diffs)
            same = same and fonts(a) == fonts(b)
            if not same:
                different.append(a.stem)
            print(  # noqa: T201
                f"{a.stem}: pagina's thuis {len(pa)}, telefoon {len(pb)}; "
                f"tekst gelijk: {'ja' if same_text else 'nee'}; "
                f"pixels anders per pagina: {', '.join(f'{d:.2%}' for d in diffs)}; "
                f"letters thuis {fonts(a)}, telefoon {fonts(b)}; "
                f"grootte {a.stat().st_size} / {b.stat().st_size} bytes"
            )
    if different:
        print("Anders dan thuis:", ", ".join(different))  # noqa: T201
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(*(Path(arg) for arg in sys.argv[1:4])))
