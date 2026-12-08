#!/usr/bin/env python3
"""Turn an app's legal Markdown (PRIVACY.md, TERMS.md) into a page in the app's folder.

Usage: python3 _tools/legal.py <app-folder> <privacy|terms> <markdown file>
Reads <app-folder>/app.json for the app's name, App Store id and accent colour.
Handles the subset the legal files use: headings, paragraphs, lists, tables,
bold, italics, links and trailing-backslash line breaks.
"""
import html, json, re, sys
from pathlib import Path

def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", lambda m: f'<a href="{link(m[2])}">{m[1]}</a>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)\*(?!\w)", r"<em>\1</em>", text)
    return text

def link(target):
    # The legal files link each other by file name; the site serves them as folders.
    return {"PRIVACY.md": "../privacy/", "TERMS.md": "../terms/"}.get(target, target)

def body(markdown):
    out, para, items, rows = [], [], [], []

    def flush():
        if para:
            out.append("<p>" + "<br>\n".join(inline(l) for l in para) + "</p>")
            para.clear()
        if items:
            out.append("<ul>\n" + "\n".join(f"<li>{inline(i)}</li>" for i in items) + "\n</ul>")
            items.clear()
        if rows:
            head, *rest = [[c.strip() for c in r.strip("|").split("|")] for r in rows if not re.match(r"^\|[-| :]+\|$", r)]
            out.append('<div class="table"><table>\n<thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead>\n<tbody>\n"
                       + "\n".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in rest) + "\n</tbody></table></div>")
            rows.clear()

    for line in markdown.splitlines():
        line = line.rstrip()
        if not line:
            flush()
        elif line.startswith("# "):
            flush()  # The page template supplies the title.
        elif line.startswith("## "):
            flush(); out.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("- "):
            if para: flush()
            items.append(line[2:])
        elif line.startswith("|"):
            rows.append(line)
        elif items:
            items[-1] += " " + line.strip()
        else:
            para.append(line.removesuffix("\\"))
    flush()
    return "\n".join(out)

def main():
    folder, kind, source = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    app = json.loads((folder / "app.json").read_text())
    markdown = source.read_text()
    title = markdown.splitlines()[0].removeprefix("# ").strip()
    updated = re.search(r"\*\*(Last updated [^*]+)\*\*", markdown)[1]
    markdown = markdown.replace(f"**{updated}**", "")
    template = (Path(__file__).parent / "legal.html").read_text()
    page = (template.replace("{{title}}", html.escape(title)).replace("{{updated}}", updated)
            .replace("{{app}}", app["name"]).replace("{{appStoreId}}", app["appStoreId"])
            .replace("{{accent}}", app["accent"]).replace("{{accentDark}}", app["accentDark"])
            .replace("{{body}}", body(markdown)))
    (folder / kind / "index.html").write_text(page)

main()
