"""Render the Markdown subset used in task results without accepting raw HTML."""

from html import escape
import re


INLINE = re.compile(r"`([^`]+)`|\*\*([^*]+)\*\*|__([^_]+)__|(?<!\w)\*([^*]+)\*(?!\w)")
HEADING = re.compile(r"^(#{1,6})\s+(.+)$")
LIST_ITEM = re.compile(r"^([-+*]|\d+[.)])\s+(.+)$")
FENCE = re.compile(r"^`{3,}([^`]*)$")
DIVIDER = re.compile(r":?-{3,}:?")


def inline(text):
    parts = []
    end = 0
    for match in INLINE.finditer(text):
        parts.append(escape(text[end:match.start()]))
        value = escape(match.group(match.lastindex))
        tag = {1: "code", 2: "strong", 3: "strong", 4: "em"}[match.lastindex]
        parts.append(f"<{tag}>{value}</{tag}>")
        end = match.end()
    parts.append(escape(text[end:]))
    return "".join(parts)


def table_cells(line):
    return [cell.strip().replace(r"\|", "|")
            for cell in re.split(r"(?<!\\)\|", line.strip().removeprefix("|").removesuffix("|"))]


def render_result(text):
    lines = text.splitlines()
    blocks = []
    paragraph = []

    def flush_paragraph():
        if paragraph:
            blocks.append("<p>" + "<br>".join(paragraph) + "</p>")
            paragraph.clear()

    index = 0
    while index < len(lines):
        line = lines[index].strip()
        index += 1
        if not line:
            flush_paragraph()
            continue
        heading = HEADING.match(line)
        item = LIST_ITEM.match(line)
        fence = FENCE.match(line)
        header = table_cells(line) if "|" in line and index < len(lines) else []
        divider = table_cells(lines[index]) if header else []
        if header and len(header) == len(divider) and all(DIVIDER.fullmatch(cell) for cell in divider):
            flush_paragraph()
            blocks.append('<div class="result-table" tabindex="0" role="region" aria-label="結果表格"><table><thead><tr>')
            blocks.extend(f'<th scope="col">{inline(cell)}</th>' for cell in header)
            blocks.append("</tr></thead><tbody>")
            index += 1
            while index < len(lines) and "|" in lines[index]:
                row = table_cells(lines[index])
                if len(row) != len(header):
                    break
                blocks.append("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>")
                index += 1
            blocks.append("</tbody></table></div>")
        elif fence:
            flush_paragraph()
            code = []
            while index < len(lines):
                code_line = lines[index]
                index += 1
                if re.fullmatch(r"`{3,}", code_line.strip()):
                    break
                code.append(code_line)
            blocks.append("<pre><code>" + escape("\n".join(code)) + "</code></pre>")
        elif heading:
            flush_paragraph()
            level = min(len(heading[1]) + 2, 6)
            blocks.append(f"<h{level}>{inline(heading[2])}</h{level}>")
        elif item:
            flush_paragraph()
            ordered = item[1][0].isdigit()
            tag = "ol" if ordered else "ul"
            blocks.append(f"<{tag}>")
            while item:
                blocks.append(f"<li>{inline(item[2])}</li>")
                item = LIST_ITEM.match(lines[index].strip()) if index < len(lines) else None
                if not item or item[1][0].isdigit() != ordered:
                    break
                index += 1
            blocks.append(f"</{tag}>")
        else:
            paragraph.append(inline(line))
    flush_paragraph()
    return '<div class="task-result">' + "".join(blocks) + "</div>"
