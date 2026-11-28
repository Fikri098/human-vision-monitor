lines = open("index.html", encoding="utf-8").read().splitlines(keepends=True)
start = 504  # 0-based line index of '<script>' (line 505)
end = 1202   # 0-based index of '</script>' (line 1203? adjust)
# Find actual script boundaries by markers
si = None
ei = None
for i, l in enumerate(lines):
    if "<!-- Application Logic -->" in l:
        # next <script>
        for j in range(i+1, len(lines)):
            if lines[j].strip() == "<script>":
                si = j
                break
    if si is not None and ei is None and i > si and lines[i].strip() == "</script>":
        ei = i
        break
print("si", si+1, "ei", ei+1)
content = "".join(lines[si+1:ei])
open("frontend/app.js", "w", encoding="utf-8").write(content)
print("written", len(content))