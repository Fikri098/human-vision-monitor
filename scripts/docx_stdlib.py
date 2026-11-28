"""Edit DOCX tanpa python-docx (C extension bisa diblokir Application Control).

Dua mode:

    python scripts/docx_stdlib.py convert <input.md> <template.docx> <output.docx>
    python scripts/docx_stdlib.py append <template.docx> <addendum.md> <output.docx>

``template.docx`` dipakai hanya sebagai sumber gaya (styles.xml, numbering.xml,
sectPr, dan namespaces); isi dokumen ditulis ulang dari Markdown pada mode
``convert`` atau ditambahkan sebelum sectPr pada mode ``append``.
"""

from __future__ import annotations

import re
import shutil
import sys
import zipfile
from pathlib import Path

DOCUMENT = "word/document.xml"
W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def escapeteks(teks: str) -> str:
    return (
        teks.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def paragraf(teks: str, gaya: str | None = None, miring: bool = False, kode: bool = False) -> str:
    ppr = f'<w:pPr><w:pStyle w:val="{gaya}"/></w:pPr>' if gaya else ""
    rpr = ""
    if miring:
        rpr = "<w:rPr><w:i/></w:rPr>"
    elif kode:
        rpr = '<w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/><w:sz w:val="18"/></w:rPr>'
    return (
        f"<w:p>{ppr}<w:r>{rpr}"
        f'<w:t xml:space="preserve">{escapeteks(teks)}</w:t></w:r></w:p>'
    )


def tabel(baris: list[list[str]]) -> str:
    if not baris:
        return ""
    kolom = len(baris[0])
    grid = "<w:tblGrid>" + "".join('<w:gridCol w:w="3000"/>' for _ in range(kolom)) + "</w:tblGrid>"
    keluaran = [f'<w:tbl><w:tblPr><w:tblStyle w:val="TableGrid"/></w:tblPr>{grid}']
    for indeks, bar in enumerate(baris):
        sel = "".join(
            f"<w:tc><w:p><w:r>"
            + ("<w:rPr><w:b/></w:rPr>" if indeks == 0 else "")
            + f'<w:t xml:space="preserve">{escapeteks(bar[c].strip() if c < len(bar) else "")}</w:t>'
            + "</w:r></w:p></w:tc>"
            for c in range(kolom)
        )
        keluaran.append(f"<w:tr>{sel}</w:tr>")
    keluaran.append("</w:tbl>")
    return "".join(keluaran)


def render(md: str) -> str:
    hasil: list[str] = []
    baris_tabel: list[list[str]] = []
    dalam_kode = False

    def siram_tabel() -> None:
        nonlocal baris_tabel
        if baris_tabel:
            hasil.append(tabel(baris_tabel))
            baris_tabel = []

    for baris in md.splitlines():
        bersih = baris.strip()
        if bersih.startswith("```"):
            siram_tabel()
            dalam_kode = not dalam_kode
            continue
        if dalam_kode:
            hasil.append(paragraf(baris, "NoSpacing", kode=True))
            continue
        if bersih.startswith("|") and "|" in bersih[1:]:
            if bersih.replace("|", "").replace("-", "").replace(":", "").strip() == "":
                continue
            baris_tabel.append([c for c in bersih.strip("|").split("|")])
            continue
        siram_tabel()
        if not bersih:
            continue
        if bersih.startswith("# "):
            hasil.append(paragraf(bersih[2:], "Heading1"))
        elif bersih.startswith("## "):
            hasil.append(paragraf(bersih[3:], "Heading2"))
        elif bersih.startswith("### "):
            hasil.append(paragraf(bersih[4:], "Heading3"))
        elif bersih.startswith("- ") or bersih.startswith("* "):
            hasil.append(paragraf(bersih[2:], "ListBullet"))
        elif bersih.startswith("> "):
            hasil.append(paragraf(bersih[2:], miring=True))
        else:
            hasil.append(paragraf(bersih))
    siram_tabel()
    return "".join(hasil)


def baca_template(path: Path) -> tuple[dict[str, bytes], str, str, str]:
    with zipfile.ZipFile(path) as z:
        entri = {i.filename: z.read(i.filename) for i in z.infolist()}
        urut = [i.filename for i in z.infolist()]
    dok = entri[DOCUMENT].decode("utf-8")
    pembuka = re.search(r"<w:document\b[^>]*>", dok)
    if not pembuka:
        raise ValueError(f"Tidak ada elemen w:document di {path}")
    sect = re.search(r"<w:sectPr\b.*?</w:sectPr>", dok, re.S)
    return entri, urut, pembuka.group(0), sect.group(0) if sect else ""


def tulis(path: Path, entri: dict[str, bytes], urut: list[str], dokumen: str) -> None:
    sementara = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(sementara, "w", zipfile.ZIP_DEFLATED) as z:
        for nama in urut:
            z.writestr(nama, dokumen.encode("utf-8") if nama == DOCUMENT else entri[nama])
    shutil.move(str(sementara), str(path))


def konversi(md_path: Path, template: Path, keluaran: Path) -> None:
    entri, urut, pembuka, sect = baca_template(template)
    isi = render(md_path.read_text(encoding="utf-8"))
    dok = f"{pembuka}<w:body>{isi}{sect}</w:body></w:document>"
    tulis(keluaran, entri, urut, dok)
    print(f"Ditulis {keluaran}")


def tambah(template: Path, keluaran: Path, addendum: Path) -> None:
    entri, urut, pembuka, sect = baca_template(template)
    dok = entri[DOCUMENT].decode("utf-8")
    if sect and "<w:sectPr" in dok:
        dok = dok.replace(sect, render(addendum.read_text(encoding="utf-8")) + sect, 1)
    else:
        dok = dok.replace("</w:body>", render(addendum.read_text(encoding="utf-8")) + "</w:body>", 1)
    tulis(keluaran, entri, urut, dok)
    print(f"Ditulis {keluaran}")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        print(__doc__)
        raise SystemExit(1)
    mode = sys.argv[1]
    if mode == "convert":
        konversi(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif mode == "append":
        tambah(Path(sys.argv[2]), Path(sys.argv[4]), Path(sys.argv[3]))
    else:
        raise SystemExit(f"Mode tidak dikenal: {mode}")
