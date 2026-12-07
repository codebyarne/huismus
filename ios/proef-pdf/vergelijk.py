# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Proef 6f (#74): de pdf's van de telefoon naast die van thuis.

    uv run python ios/proef-pdf/vergelijk.py <thuis> <telefoon> <uit>

Per factuur: aantal pagina's, letters (pdffonts), tekst gelijk (pdftotext), en per
pagina het deel van de pixels dat verschilt bij 100 dpi; plus een beeld naast
elkaar (links thuis, rechts telefoon, in het midden het verschil in rood).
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


def main(home: Path, phone: Path, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for a in sorted(home.glob("*.pdf")):
        b = phone / a.name
        if not b.exists():
            print(f"{a.stem}: GEEN pdf van de telefoon")  # noqa: T201
            continue
        with tempfile.TemporaryDirectory() as ta, tempfile.TemporaryDirectory() as tb:
            pa, pb = pages(a, Path(ta)), pages(b, Path(tb))
            diffs = []
            for n, (x, y) in enumerate(zip(pa, pb, strict=False), 1):
                if x.size != y.size:
                    y = y.resize(x.size)
                d = ImageChops.difference(x, y).convert("L").point(lambda v: 255 if v > 40 else 0)
                share = sum(d.histogram()[255:]) / (x.width * x.height)
                diffs.append(f"{share:.2%}")
                red = Image.new("RGB", x.size, "white")
                red.paste((220, 30, 30), mask=d)
                side = Image.new("RGB", (x.width * 3 + 20, x.height), (200, 200, 200))
                side.paste(x, (0, 0))
                side.paste(red, (x.width + 10, 0))
                side.paste(y, (x.width * 2 + 20, 0))
                side.save(out / f"{a.stem}-p{n}.png")
            same_text = text(a).split() == text(b).split()
            print(  # noqa: T201
                f"{a.stem}: pagina's thuis {len(pa)}, telefoon {len(pb)}; "
                f"tekst gelijk: {'ja' if same_text else 'nee'}; "
                f"pixels anders per pagina: {', '.join(diffs)}; "
                f"letters thuis {fonts(a)}, telefoon {fonts(b)}; "
                f"grootte {a.stat().st_size} / {b.stat().st_size} bytes"
            )


if __name__ == "__main__":
    main(*(Path(arg) for arg in sys.argv[1:4]))
