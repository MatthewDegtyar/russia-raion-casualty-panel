"""Render the ISW memo to PDF via pandoc + tectonic.

Pipeline: markdown -> light preprocess -> pandoc -> LaTeX -> tectonic -> PDF.

Adapted from h1b_fee_analysis/src/render_memo_pdf.py. Same toolchain (pandoc
3.5 + tectonic 0.16.x, both at ~/bin/), same Times New Roman fontspec setup
for Cyrillic + Latin coverage. The currency-dollar regex is retained even
though this memo uses rubles; it's a harmless no-op when there are no $
signs followed by digits.

Usage:
    python3 src/render_memo_pdf.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MEMO_STEM = "russia_enlistment_fiscal_strain"
PREAMBLE = ROOT / "memo" / "_preamble.tex"
TMP_MD = ROOT / "memo" / "_pandoc_input.md"

HOME_BIN = Path.home() / "bin"

RE_PAGE_BREAK_HEADING = re.compile(
    r"^(#{1,6}[^\n]*?)\s*\{:\s*\.page-break-before\s*\}",
    re.MULTILINE,
)
RE_CURRENCY_DOLLAR = re.compile(r"(?<!\\)\$(?=\d)(?!\d\$)")
# Markdown image with a relative path: ![alt](../figures/foo.png) or
# ![alt](figures/foo.png). Pandoc resolves these against its CWD, not against
# the input markdown file's directory, so figures silently fail to embed when
# the script is run from anywhere other than the memo/ directory. Rewrite to
# absolute paths during preprocessing.
RE_RELATIVE_IMAGE = re.compile(r"!\[([^\]]*)\]\(((?:\.\./|\./|[^/\)][^\)]*)([^\)]+))\)")


def preprocess(src: str, md_dir: Path) -> str:
    def page_break_sub(match: re.Match) -> str:
        return f"\\newpage\n\n{match.group(1).rstrip()}"

    def image_path_sub(match: re.Match) -> str:
        alt = match.group(1)
        rel = match.group(2)
        if rel.startswith(("http://", "https://", "/")):
            return match.group(0)
        absolute = (md_dir / rel).resolve()
        return f"![{alt}]({absolute})"

    src = RE_PAGE_BREAK_HEADING.sub(page_break_sub, src)
    src = RE_CURRENCY_DOLLAR.sub(r"\\$", src)
    src = RE_RELATIVE_IMAGE.sub(image_path_sub, src)
    return src


PREAMBLE_TEX = r"""
\usepackage{amssymb}
\usepackage{nicefrac}
\usepackage{booktabs}
\usepackage{array}
\usepackage{longtable}
\usepackage{microtype}
\usepackage{xcolor}
\usepackage{hyperref}
\hypersetup{
    colorlinks=true,
    linkcolor=NavyBlue,
    urlcolor=NavyBlue,
    citecolor=NavyBlue,
}
\setlength{\parskip}{0.4em}
\setlength{\parindent}{0pt}
\renewcommand{\arraystretch}{1.05}
\usepackage{titlesec}
\titleformat{\section}{\normalfont\large\bfseries}{}{0pt}{}
\titleformat{\subsection}{\normalfont\normalsize\bfseries}{}{0pt}{}
\titleformat{\subsubsection}{\normalfont\normalsize\bfseries}{}{0pt}{}
\titlespacing*{\section}{0pt}{1.4em}{0.4em}
\titlespacing*{\subsection}{0pt}{1em}{0.25em}
\titlespacing*{\subsubsection}{0pt}{0.8em}{0.2em}
\usepackage{caption}
\captionsetup{font=footnotesize, labelfont=bf, skip=4pt}
""".strip()


def main() -> int:
    pandoc = shutil.which("pandoc") or str(HOME_BIN / "pandoc")
    tectonic = shutil.which("tectonic") or str(HOME_BIN / "tectonic")
    if not Path(pandoc).exists():
        raise SystemExit(f"pandoc not found at {pandoc}")
    if not Path(tectonic).exists():
        raise SystemExit(f"tectonic not found at {tectonic}")

    stem = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_MEMO_STEM
    memo_md = ROOT / "memo" / f"{stem}.md"
    memo_pdf = ROOT / "memo" / f"{stem}.pdf"
    if not memo_md.exists():
        raise SystemExit(f"memo source not found: {memo_md}")

    src = memo_md.read_text(encoding="utf-8")
    src = preprocess(src, memo_md.parent)
    TMP_MD.write_text(src, encoding="utf-8")
    PREAMBLE.write_text(PREAMBLE_TEX, encoding="utf-8")

    env = os.environ.copy()
    env["PATH"] = f"{HOME_BIN}:{env.get('PATH', '')}"

    cmd = [
        pandoc,
        str(TMP_MD),
        "-o", str(memo_pdf),
        "--pdf-engine", tectonic,
        "--from", "markdown+tex_math_dollars+pipe_tables+raw_tex+yaml_metadata_block",
        "--to", "latex",
        "-V", "documentclass=article",
        "-V", "fontsize=11pt",
        "-V", "mainfont=Times New Roman",
        "-V", "geometry:margin=1in",
        "-V", "linestretch=1.15",
        "-V", "colorlinks=true",
        "-V", "linkcolor=NavyBlue",
        "-V", "urlcolor=NavyBlue",
        "-H", str(PREAMBLE),
    ]
    print("running:", " ".join(cmd))
    result = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if result.returncode != 0:
        print("STDOUT:", result.stdout)
        print("STDERR:", result.stderr)
        raise SystemExit(f"pandoc failed (exit {result.returncode})")

    size_kb = memo_pdf.stat().st_size / 1024
    print(f"wrote {memo_pdf} ({size_kb:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
