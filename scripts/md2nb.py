"""Convert a Lathe-style Markdown tutorial into a Jupyter notebook.

Fenced code blocks become executable cells; prose, callouts, diagrams and
illustrative output blocks stay as Markdown. By default only ``python`` blocks
are made executable. Override per block with an info-string flag:

    ```python          -> executable code cell
    ```python norun    -> stays Markdown
    ```bash run        -> executable code cell (wrapped in %%bash)
    ```bash            -> stays Markdown
    ```                -> stays Markdown (output / ASCII art)

Usage:
    python scripts/md2nb.py part-01.md
    python scripts/md2nb.py part-01.md -o notebooks/part-01.ipynb
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

import nbformat

EXEC_LANGS = {"py", "python"}
SHELL_LANGS = {"bash", "console", "sh", "shell", "zsh"}

FENCE = re.compile(
    r"^```(?P<info>[^\n]*)\n(?P<body>.*?)\n```[ \t]*$",
    re.DOTALL | re.MULTILINE,
)


def is_executable(lang, flags, exec_langs):
    if "norun" in flags:
        return False
    if "run" in flags:
        return True
    return lang in exec_langs


def code_cell(lang, body, shell_langs):
    if lang in shell_langs:
        body = "%%bash\n" + body
    return nbformat.v4.new_code_cell(body)


def convert(text, exec_langs=EXEC_LANGS, shell_langs=SHELL_LANGS):
    cells = []
    buf = []
    cut = 0

    def flush_markdown():
        chunk = "".join(buf).strip("\n")
        if chunk.strip():
            cells.append(nbformat.v4.new_markdown_cell(chunk))
        buf.clear()

    for m in FENCE.finditer(text):
        tokens = m.group("info").split()
        lang = tokens[0].lower() if tokens else ""
        flags = {t.lower() for t in tokens[1:]}
        if not is_executable(lang, flags, exec_langs):
            continue
        buf.append(text[cut : m.start()])
        flush_markdown()
        cells.append(code_cell(lang, m.group("body"), shell_langs))
        cut = m.end()

    buf.append(text[cut:])
    flush_markdown()
    return cells


def build_notebook(cells, kernel):
    nb = nbformat.v4.new_notebook()
    nb["cells"] = cells
    nb["metadata"]["kernelspec"] = {
        "display_name": kernel,
        "language": "python",
        "name": kernel,
    }
    return nb


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("input", type=Path, help="source Markdown file")
    parser.add_argument(
        "-o", "--output", type=Path,
        help="output notebook (default: input with .ipynb suffix)",
    )
    parser.add_argument(
        "--exec-langs", default="python,py",
        help="comma-separated languages made executable without a 'run' flag",
    )
    parser.add_argument("--kernel", default="python3", help="kernelspec name")
    args = parser.parse_args(argv)

    if not args.input.is_file():
        parser.error(f"input not found: {args.input}")

    exec_langs = {s.strip().lower() for s in args.exec_langs.split(",") if s.strip()}
    output = args.output or args.input.with_suffix(".ipynb")
    output.parent.mkdir(parents=True, exist_ok=True)

    cells = convert(args.input.read_text(encoding="utf-8"), exec_langs=exec_langs)
    notebook = build_notebook(cells, args.kernel)
    with output.open("w", encoding="utf-8") as f:
        nbformat.write(notebook, f)

    n_code = sum(c.cell_type == "code" for c in cells)
    print(f"{args.input} -> {output}  ({len(cells)} cells, {n_code} code)")


if __name__ == "__main__":
    main()
