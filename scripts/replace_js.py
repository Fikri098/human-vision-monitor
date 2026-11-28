lines = open("index.html", encoding="utf-8").read().splitlines(keepends=True)
# find markers
si = ei = None
for i, l in enumerate(lines):
    if "<!-- Application Logic -->" in l:
        for j in range(i+1, len(lines)):
            if lines[j].strip() == "<script>":
                si = j
                break
    if si is not None and ei is None and i > si and lines[i].strip() == "</script>":
        ei = i
        break
new = lines[:si] + ['  <script src="/frontend/app.js"></script>\n'] + lines[ei+1:]
open("index.html", "w", encoding="utf-8").write("".join(new))
print("done, new length lines", len(new))