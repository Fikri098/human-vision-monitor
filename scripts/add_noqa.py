import os
for fn in ["tests/test_admin.py", "tests/test_pdf_export.py", "tests/test_api_suite.py"]:
    lines = open(fn, encoding="utf-8").read().splitlines()
    out = []
    for ln in lines:
        if (ln.startswith("from ") or ln.startswith("import ")) and "noqa" not in ln:
            out.append(ln + "  # noqa: E402")
        else:
            out.append(ln)
    open(fn, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("done", fn)