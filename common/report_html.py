r"""
Turn a pipeline step report (Markdown) into one self-contained HTML file with the
figures embedded, so it opens in any browser and can be sent as a single file.

  python report_html.py <site>\pipeline\report\01_watershed.md [--open]

Writes 01_watershed.html next to the .md. Handles the Markdown the step reports use:
headings, paragraphs, bullet / numbered lists, tables, images, code blocks,
**bold**, *italic* and `code`. No extra packages needed.
"""
import argparse
import base64
import html
import mimetypes
import os
import re
import sys

CSS = """body{font-family:"Segoe UI","Leelawadee UI",Tahoma,"Noto Sans Thai",Arial,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;
color:#222;line-height:1.5}h1{border-bottom:2px solid #1f5fbf;padding-bottom:6px}h2{margin-top:32px;
color:#1f5fbf}table{border-collapse:collapse;margin:12px 0;font-size:14px}th,td{border:1px solid #ccc;
padding:4px 8px;text-align:left}th{background:#eef3fb}img{max-width:100%;border:1px solid #ddd;margin:8px 0}
code{background:#f3f3f3;padding:1px 4px;border-radius:3px}pre{background:#f3f3f3;padding:10px;overflow-x:auto}
p em:only-child{color:#555}"""


def inline(s, base):
    s = html.escape(s, quote=False)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*]+)\*(?![\w*])", r"<em>\1</em>", s)
    s = s.replace("\\*", "*")

    def img(m):
        path = os.path.join(base, html.unescape(m.group(2)))
        mime = mimetypes.guess_type(path)[0] or "image/png"
        with open(path, "rb") as f:
            data = base64.b64encode(f.read()).decode()
        return f'<img alt="{m.group(1)}" src="data:{mime};base64,{data}">'

    return re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", img, s)


def convert(md_text, base):
    out, lines, i = [], md_text.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre>" + html.escape("\n".join(lines[i + 1:j])) + "</pre>")
            i = j + 1
        elif m := re.match(r"(#{1,4}) (.*)", line):
            n = len(m.group(1))
            out.append(f"<h{n}>{inline(m.group(2), base)}</h{n}>")
            i += 1
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"\|[\s\-|:]+\|$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            t = "<table><tr>" + "".join(f"<th>{inline(c, base)}</th>" for c in rows[0]) + "</tr>"
            t += "".join("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>" for r in rows[1:])
            out.append(t + "</table>")
        elif re.match(r"(\s*)([-*]|\d+\.) ", line):
            items = []  # [indent, list tag, text]; indented items nest under the item above
            while i < len(lines) and (re.match(r"\s*([-*]|\d+\.) ", lines[i]) or
                                      (lines[i].startswith("  ") and lines[i].strip() and items)):
                if m := re.match(r"(\s*)([-*]|\d+\.) (.*)", lines[i]):
                    items.append([len(m.group(1)), "ul" if m.group(2) in "-*" else "ol", m.group(3)])
                else:
                    items[-1][2] += " " + lines[i].strip()
                i += 1

            def render(items):
                h, k = f"<{items[0][1]}>", 0
                while k < len(items):
                    j = k + 1
                    while j < len(items) and items[j][0] > items[k][0]:
                        j += 1
                    sub = render(items[k + 1:j]) if j > k + 1 else ""
                    h += f"<li>{inline(items[k][2], base)}{sub}</li>"
                    k = j
                return h + f"</{items[0][1]}>"

            out.append(render(items))
        elif line.strip():
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#|\||```|\s*([-*]|\d+\.) )", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(para), base)}</p>")
        else:
            i += 1
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("md")
    ap.add_argument("--open", action="store_true", help="open the result in the default browser")
    a = ap.parse_args()
    with open(a.md, encoding="utf-8") as f:
        text = f.read()
    title = next((l[2:] for l in text.splitlines() if l.startswith("# ")), os.path.basename(a.md))
    body = convert(text, os.path.dirname(os.path.abspath(a.md)))
    out = os.path.abspath(os.path.splitext(a.md)[0] + ".html")
    with open(out, "w", encoding="utf-8") as f:
        lang = "th" if a.md.lower().endswith("_th.md") else "en"
        f.write(f"<!doctype html><html lang='{lang}'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
                f"<style>{CSS}</style></head><body>{body}</body></html>")
    print("wrote", out, f"({os.path.getsize(out) / 1e6:.1f} MB)")
    if a.open:
        os.startfile(out)


if __name__ == "__main__":
    sys.exit(main())
