"""Notion block JSON -> Markdown renderer, shared by build_corpus.py."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent / "data" / "raw"

# Populated by load_raw() so rich_text() can resolve "page mention" (‣) marks
# to the referenced page's title without threading `blocks` through every call site.
_BLOCKS = {}


def load_raw():
    global _BLOCKS
    blocks = json.loads((BASE / "blocks.json").read_text(encoding="utf-8"))
    collections = json.loads((BASE / "collections.json").read_text(encoding="utf-8"))
    collection_views = json.loads((BASE / "collection_views.json").read_text(encoding="utf-8"))
    _BLOCKS = blocks
    return blocks, collections, collection_views


def _page_mention_title(page_id):
    b = _BLOCKS.get(page_id)
    if not b:
        return f"[linked page {page_id}]"
    props = b.get("properties", {}) or {}
    t = props.get("title")
    return rich_text(t) if t else f"[untitled page {page_id}]"


def rich_text(segments):
    if not segments:
        return ""
    out = []
    for seg in segments:
        if not seg:
            continue
        text = seg[0]
        marks = seg[1] if len(seg) > 1 else []
        if text == "‣" and marks:  # "‣" page/user mention marker
            for m in marks:
                if m and m[0] == "p" and len(m) > 1:
                    out.append(_page_mention_title(m[1]))
                    break
            continue
        prefix = suffix = ""
        link = None
        for m in marks or []:
            if not m:
                continue
            code = m[0]
            if code == "b":
                prefix += "**"
                suffix = "**" + suffix
            elif code == "i":
                prefix += "_"
                suffix = "_" + suffix
            elif code == "s":
                prefix += "~~"
                suffix = "~~" + suffix
            elif code == "c":
                prefix += "`"
                suffix = "`" + suffix
            elif code == "a" and len(m) > 1:
                link = m[1]
        if text is None:
            text = ""
        if link:
            out.append(f"{prefix}[{text}]({link}){suffix}")
        else:
            out.append(f"{prefix}{text}{suffix}")
    return "".join(out)


def title_of(block):
    props = block.get("properties", {})
    t = props.get("title")
    return rich_text(t) if t else ""


def table_row_cells(block, column_order):
    props = block.get("properties", {}) or {}
    cells = []
    for col in column_order:
        val = props.get(col)
        cells.append(rich_text(val) if val else "")
    return cells


def render_children(block_ids, blocks, depth, lines):
    for bid in block_ids:
        render_block(bid, blocks, depth, lines)


def render_block(bid, blocks, depth, lines):
    b = blocks.get(bid)
    if not b:
        lines.append(("  " * depth) + f"<!-- missing block {bid} -->")
        return
    btype = b.get("type")
    indent = "  " * depth
    content = b.get("content", [])

    if btype == "page":
        t = title_of(b)
        lines.append(f"\n{'#' * min(depth + 2, 6)} {t}\n")
        render_children(content, blocks, depth, lines)
        return

    if btype in ("text",):
        txt = title_of(b)
        if txt.strip():
            lines.append(f"{indent}{txt}")
        render_children(content, blocks, depth + 1, lines)
        return

    if btype == "sub_header":
        lines.append(f"\n{'#' * min(depth + 3, 6)} {title_of(b)}\n")
        render_children(content, blocks, depth, lines)
        return

    if btype == "sub_sub_header":
        lines.append(f"\n{'#' * min(depth + 4, 6)} {title_of(b)}\n")
        render_children(content, blocks, depth, lines)
        return

    if btype == "callout":
        txt = title_of(b)
        emoji = (b.get("format", {}) or {}).get("page_icon", "")
        lines.append(f"{indent}> {emoji} {txt}".rstrip())
        render_children(content, blocks, depth + 1, lines)
        return

    if btype == "quote":
        lines.append(f"{indent}> {title_of(b)}")
        render_children(content, blocks, depth + 1, lines)
        return

    if btype == "bulleted_list":
        lines.append(f"{indent}- {title_of(b)}")
        render_children(content, blocks, depth + 1, lines)
        return

    if btype == "numbered_list":
        lines.append(f"{indent}1. {title_of(b)}")
        render_children(content, blocks, depth + 1, lines)
        return

    if btype == "toggle":
        txt = title_of(b)
        if txt.strip():
            lines.append(f"\n{indent}**{txt}**\n")
        render_children(content, blocks, depth, lines)
        return

    if btype == "divider":
        lines.append("\n---\n")
        return

    if btype == "column_list":
        render_children(content, blocks, depth, lines)
        return

    if btype == "column":
        render_children(content, blocks, depth, lines)
        return

    if btype == "image":
        caption = title_of(b)
        # No real image URL is captured (see get_file_download_urls for that);
        # putting the caption as alt text, not as the URL slot, keeps this
        # readable without looking like a (broken) working image link.
        lines.append(f"{indent}![{caption}]" if caption else f"{indent}![image]")
        return

    if btype == "file":
        lines.append(f"{indent}[file: {title_of(b)}]")
        return

    if btype == "table":
        fmt = b.get("format", {}) or {}
        column_order = fmt.get("table_block_column_order", [])
        header_map = fmt.get("table_block_column_header_names", {}) or {}
        # Simple (non-database) Notion tables often don't store header labels in
        # format; the user's header row is just the first table_row, styled bold.
        # Only emit a synthetic header+separator when we have real header text,
        # to avoid printing raw column codes (c0nyk, c16nw, ...).
        if header_map:
            headers = [header_map.get(c, c) for c in column_order]
            lines.append("| " + " | ".join(headers) + " |")
            lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
        for rid in content:
            rb = blocks.get(rid)
            if not rb:
                continue
            cells = table_row_cells(rb, column_order)
            escaped = [c.replace("\n", "<br>").replace("|", "\\|") for c in cells]
            lines.append("| " + " | ".join(escaped) + " |")
        return

    if btype == "table_row":
        return

    if btype == "alias":
        ap = (b.get("format", {}) or {}).get("alias_pointer", {})
        target = ap.get("id")
        target_block = blocks.get(target)
        target_title = title_of(target_block) if target_block else None
        if target_title:
            lines.append(f"{indent}→ 관련 제품: **{target_title}**")
        else:
            lines.append(f"{indent}(see: {target})")
        return

    if btype in ("collection_view", "collection_view_page"):
        lines.append(f"{indent}[collection view: {bid}]")
        return

    txt = title_of(b)
    if txt.strip():
        lines.append(f"{indent}{txt}")
    render_children(content, blocks, depth + 1, lines)


def render_page_to_markdown(page_id, blocks):
    lines = []
    render_block(page_id, blocks, 0, lines)
    return "\n".join(lines)
