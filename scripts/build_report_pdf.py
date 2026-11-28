"""Gộp hồ sơ nộp (Markdown) thành 1 PDF: submission/BAO_CAO_DU_AN.pdf — in bằng Chrome headless.

    python scripts/build_report_pdf.py

shortcut: bộ chuyển Markdown tự viết chỉ hỗ trợ cú pháp các file nộp đang dùng (tiêu đề, bảng, danh sách, code, ảnh, link, đậm/nghiêng);
dùng thư viện markdown/pandoc nếu tài liệu cần cú pháp khác."""
import html, os, re, subprocess, sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUB = os.path.join(HERE, "submission")
PARTS = [  # (tiêu đề phần, file)
    ("Phần 1 — Tổng quan & cài đặt", "README.md"),
    ("Phần 2 — Kiến trúc: tổng quan", "architecture_docs/README.md"),
    ("Phần 2.1 — Hệ thống & vòng lặp harness", "architecture_docs/01_SYSTEM_AND_HARNESS_LOOP.md"),
    ("Phần 2.2 — Thiết kế bộ nhớ", "architecture_docs/02_MEMORY_DESIGN.md"),
    ("Phần 2.3 — Danh mục tool", "architecture_docs/03_TOOL_CATALOG.md"),
    ("Phần 2.4 — Quyết định thiết kế", "architecture_docs/04_DESIGN_DECISIONS.md"),
    ("Phần 3 — Dataset", "DATASET.md"),
    ("Phần 4 — Báo cáo đánh giá", "EVALUATION_REPORT.md"),
]
CHROME = next((p for p in (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe") if os.path.exists(p)), None)


def inline(t: str, base: str) -> str:
    t = html.escape(t, quote=False)
    def img(m):
        src = m.group(2)
        if not re.match(r"https?:", src):
            src = "file:///" + os.path.abspath(os.path.join(base, src)).replace("\\", "/")
        return f'<img alt="{m.group(1)}" src="{src}">'
    t = re.sub(r"!\[([^\]]*)\]\(([^)\s]+)\)", img, t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<span class="ln">\1</span>', t)   # link nội bộ repo: giữ chữ (PDF không mở được file repo)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", t)
    return t


def md_to_html(md: str, base: str) -> str:
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
            continue
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            cells = lambda r: [c.strip() for c in r.strip().strip("|").split("|")]
            rows = [f"<tr>{''.join(f'<th>{inline(c, base)}</th>' for c in cells(ln))}</tr>"]
            i += 2
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(f"<tr>{''.join(f'<td>{inline(c, base)}</td>' for c in cells(lines[i]))}</tr>")
                i += 1
            out.append("<table>" + "".join(rows) + "</table>")
            continue
        m = re.match(r"^(#{1,6})\s+(.*)", ln)
        if m:
            lv = min(len(m.group(1)) + 1, 6)       # h1 của từng file thành h2: h1 dành cho tiêu đề phần
            out.append(f"<h{lv}>{inline(m.group(2), base)}</h{lv}>")
        elif re.match(r"^\s*([-*]|\d+\.)\s+", ln):
            items, ordered = [], bool(re.match(r"^\s*\d+\.", ln))
            while i < len(lines) and re.match(r"^\s*([-*]|\d+\.)\s+", lines[i]):
                depth = (len(lines[i]) - len(lines[i].lstrip())) // 2
                items.append(f'<li style="margin-left:{depth * 1.2}em">' + inline(re.sub(r"^\s*([-*]|\d+\.)\s+", "", lines[i]), base) + "</li>")
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>{''.join(items)}</{tag}>")
            continue
        elif ln.startswith(">"):
            out.append("<blockquote>" + inline(ln.lstrip("> "), base) + "</blockquote>")
        elif re.match(r"^-{3,}\s*$", ln):
            out.append("<hr>")
        elif ln.strip():
            out.append("<p>" + inline(ln, base) + "</p>")
        i += 1
    return "\n".join(out)


CSS = """@page{size:A4;margin:16mm 14mm}body{font-family:'Segoe UI',Arial,sans-serif;font-size:10.5pt;line-height:1.45;color:#1a1a1a}
h1{font-size:20pt;border-bottom:3px solid #e07b14;padding-bottom:4px;page-break-before:always}h1.first{page-break-before:avoid}
h2{font-size:15pt;color:#0f3d6e;margin-top:18px}h3{font-size:12.5pt;color:#0f3d6e}h4,h5,h6{font-size:11pt}
table{border-collapse:collapse;width:100%;margin:8px 0;font-size:8.8pt;page-break-inside:auto}tr{page-break-inside:avoid}
th,td{border:1px solid #c9ced6;padding:3px 5px;vertical-align:top}th{background:#eef2f7}
code{font-family:Consolas,monospace;font-size:8.8pt;background:#f3f4f6;padding:0 2px;word-break:break-all}
pre{background:#f3f4f6;padding:6px;font-size:8.5pt;white-space:pre-wrap}img{max-width:100%;margin:6px 0}
blockquote{border-left:4px solid #e07b14;margin:6px 0;padding:2px 10px;background:#fff7ee}.ln{color:#0f3d6e}
.cover{text-align:center;margin-top:60mm}.cover h1{border:none;page-break-before:avoid;font-size:26pt}"""


def main() -> int:
    body = ['<div class="cover"><h1 class="first">Team4Shop Harness Agent</h1><p style="font-size:14pt">Báo cáo dự án — Sudo Code 2026, M1</p>'
            '<p>Gộp từ hồ sơ nộp trong repo (<code>submission/</code>). Bản Markdown trên GitHub là bản gốc; PDF này dùng để đọc liền mạch.</p></div>']
    toc = "".join(f"<li>{t}</li>" for t, _ in PARTS)
    body.append(f"<h1>Mục lục</h1><ol>{toc}</ol>")
    for title, rel in PARTS:
        path = os.path.join(SUB, rel)
        body.append(f"<h1>{html.escape(title)}</h1>")
        body.append(md_to_html(open(path, encoding="utf-8").read(), os.path.dirname(path)))
    out_html = os.path.join(SUB, "BAO_CAO_DU_AN.html")
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Báo cáo dự án Team4Shop</title><style>{CSS}</style></head><body>{"".join(body)}</body></html>')
    if not CHROME:
        print("không thấy Chrome/Edge — chỉ tạo", out_html)
        return 1
    pdf = os.path.join(SUB, "BAO_CAO_DU_AN.pdf")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--allow-file-access-from-files", "--no-pdf-header-footer",
                    f"--print-to-pdf={pdf}", "file:///" + out_html.replace("\\", "/")], check=True, timeout=180)
    os.remove(out_html)
    print(pdf, os.path.getsize(pdf) // 1024, "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
