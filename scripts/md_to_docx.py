"""Konversi Markdown sederhana ke DOCX (python-docx)."""
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt


def convert(md_path: Path, docx_path: Path):
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    lines = md_path.read_text(encoding="utf-8").splitlines()
    i = 0
    in_code = False
    table_rows = []

    def flush_table():
        nonlocal table_rows
        if not table_rows:
            return
        # header = first row
        cols = len(table_rows[0])
        t = doc.add_table(rows=0, cols=cols)
        t.style = "Table Grid"
        for idx, row in enumerate(table_rows):
            cells = t.add_row().cells
            for c in range(cols):
                val = row[c].strip() if c < len(row) else ""
                cells[c].text = val
            if idx == 0:
                for c in range(cols):
                    for p in cells[c].paragraphs:
                        for r in p.runs:
                            r.bold = True
        table_rows = []

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Code fence
        if stripped.startswith("```"):
            flush_table()
            in_code = not in_code
            i += 1
            continue
        if in_code:
            p = doc.add_paragraph(line)
            p.style = doc.styles["No Spacing"] if "No Spacing" in doc.styles else None
            for r in p.runs:
                r.font.name = "Consolas"
                r.font.size = Pt(9)
            i += 1
            continue

        # Table row
        if stripped.startswith("|") and "|" in stripped[1:]:
            flush_prev = False
            if stripped.replace("|", "").replace("-", "").replace(":", "").strip() == "":
                i += 1
                continue
            cells = [c for c in stripped.strip("|").split("|")]
            table_rows.append(cells)
            i += 1
            continue
        else:
            flush_table()

        if stripped == "":
            i += 1
            continue

        if stripped.startswith("# "):
            doc.add_heading(stripped[2:], level=1)
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:], level=2)
        elif stripped.startswith("### "):
            doc.add_heading(stripped[4:], level=3)
        elif stripped.startswith("- ") or stripped.startswith("* "):
            doc.add_paragraph(stripped[2:], style="List Bullet")
        elif stripped.startswith("> "):
            p = doc.add_paragraph(stripped[2:])
            p.italic = True
        else:
            doc.add_paragraph(stripped)

        i += 1

    flush_table()
    doc.save(str(docx_path))
    print(f"Saved {docx_path}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: md_to_docx.py <input.md> <output.docx>")
        raise SystemExit(1)
    convert(Path(sys.argv[1]), Path(sys.argv[2]))