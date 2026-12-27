"""Deterministic Markdown section extraction with source offsets."""

from __future__ import annotations

import re
from collections import defaultdict

from app.veridiff.models import SectionBlock

_HEADING = re.compile(
    r"^(?P<marks>#{1,6})[ \t]+(?P<title>.+?)[ \t]*#*[ \t]*$",
    re.MULTILINE,
)
_FENCE = re.compile(r"^[ \t]{0,3}(?P<marker>`{3,}|~{3,})")
_RST_ADORN = re.compile(r"^([=\-~^\"'`:#+*_<>])\1{2,}[ \t]*$")


def _fenced_line_ranges(text: str) -> list[tuple[int, int]]:
    """Return [start, end) character ranges covered by fenced code blocks."""
    ranges: list[tuple[int, int]] = []
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_start = 0
    offset = 0
    for line in text.splitlines(keepends=True):
        match = _FENCE.match(line)
        if not in_fence:
            if match:
                marker = match.group("marker")
                in_fence = True
                fence_char = marker[0]
                fence_len = len(marker)
                fence_start = offset
        else:
            if match:
                marker = match.group("marker")
                rest = line[match.end():].strip()
                if marker[0] == fence_char and len(marker) >= fence_len and not rest:
                    ranges.append((fence_start, offset + len(line)))
                    in_fence = False
        offset += len(line)
    if in_fence:
        ranges.append((fence_start, len(text)))
    return ranges


def _inside_ranges(pos: int, ranges: list[tuple[int, int]]) -> bool:
    return any(start <= pos < end for start, end in ranges)


def _find_rst_headings(text: str) -> list[tuple[int, int, str, str, str]]:
    """Detect reStructuredText underline (and overline+underline) section headings.

    Returns tuples of (start, end, title, raw_heading_line, style_key) where
    style_key captures adornment character + overline flag so section nesting
    levels are assigned in order of first appearance (per reST specification).
    """
    lines = text.splitlines(keepends=True)
    offsets: list[int] = []
    pos = 0
    for line in lines:
        offsets.append(pos)
        pos += len(line)

    found: list[tuple[int, int, str, str, str]] = []
    i = 0
    while i < len(lines):
        cur = lines[i].rstrip("\r\n")
        # Overline + title + underline
        if (
            i + 2 < len(lines)
            and _RST_ADORN.match(cur)
            and lines[i + 1].strip()
            and _RST_ADORN.match(lines[i + 2].rstrip("\r\n"))
            and lines[i + 2].strip()[0] == cur.strip()[0]
            and len(lines[i + 2].strip()) >= len(lines[i + 1].strip())
        ):
            char = cur.strip()[0]
            title = lines[i + 1].strip()
            start = offsets[i]
            end = offsets[i + 2] + len(lines[i + 2].rstrip("\r\n"))
            found.append((start, end, title, text[start:end], f"over:{char}"))
            i += 3
            continue
        # Title + underline
        if (
            i + 1 < len(lines)
            and cur.strip()
            and not cur.startswith((" ", "\t", "..", ":", "|"))
            and not _RST_ADORN.match(cur)
            and _RST_ADORN.match(lines[i + 1].rstrip("\r\n"))
            and len(lines[i + 1].strip()) >= len(cur.strip())
        ):
            # Ignore table borders or directive bodies preceded by non-blank text
            prev_blank = (i == 0) or (not lines[i - 1].strip())
            if prev_blank:
                char = lines[i + 1].strip()[0]
                title = cur.strip()
                start = offsets[i]
                end = offsets[i + 1] + len(lines[i + 1].rstrip("\r\n"))
                found.append((start, end, title, text[start:end], f"under:{char}"))
                i += 2
                continue
        i += 1
    return found


def parse_rst_sections(text: str) -> list[SectionBlock]:
    """Split reStructuredText into heading-aligned blocks with exact offsets."""
    if not text:
        return []
    headings = _find_rst_headings(text)
    if not headings:
        start, end = _trimmed_bounds(text, 0, len(text))
        if start == end:
            return []
        value = text[start:end]
        return [
            SectionBlock(
                "Document", None, None, None, None,
                value, start, end, value, start, end,
            )
        ]

    style_levels: dict[str, int] = {}
    sections: list[SectionBlock] = []
    preamble_start, preamble_end = _trimmed_bounds(text, 0, headings[0][0])
    if preamble_start < preamble_end:
        value = text[preamble_start:preamble_end]
        sections.append(
            SectionBlock(
                "Document", None, None, None, None,
                value, preamble_start, preamble_end,
                value, preamble_start, preamble_end,
            )
        )

    stack: list[tuple[int, str]] = []
    sibling_counts: dict[tuple[tuple[str, ...], str], int] = defaultdict(int)
    for idx, (h_start, h_end, title, h_raw, style_key) in enumerate(headings):
        if style_key not in style_levels:
            style_levels[style_key] = len(style_levels) + 1
        level = style_levels[style_key]
        while stack and stack[-1][0] >= level:
            stack.pop()
        parent_path = tuple(label for _, label in stack)
        key = (parent_path, title)
        sibling_counts[key] += 1
        occurrence = sibling_counts[key]
        label = title if occurrence == 1 else f"{title} [{occurrence}]"
        stack.append((level, label))
        section_path = " > ".join(item for _, item in stack)

        body_start = h_end
        if text.startswith("\r\n", body_start):
            body_start += 2
        elif text.startswith("\n", body_start) or text.startswith("\r", body_start):
            body_start += 1
        body_end = headings[idx + 1][0] if idx + 1 < len(headings) else len(text)
        start, end = _trimmed_bounds(text, body_start, body_end)
        body = text[start:end]
        sections.append(
            SectionBlock(
                section_path=section_path,
                heading=title,
                heading_line=h_raw,
                heading_start=h_start,
                heading_end=h_end,
                text=body,
                start_offset=start,
                end_offset=end,
                verbatim_text=text[h_start:body_end],
                verbatim_start=h_start,
                verbatim_end=body_end,
            )
        )
    return sections


def parse_markdown_sections(text: str) -> list[SectionBlock]:
    """Split Markdown into direct-content heading blocks.

    A block ends at the next heading, so child sections are represented
    independently rather than duplicated inside their parent's text. All
    offsets are Python string indices and end offsets are exclusive.

    ATX heading lines inside fenced code blocks (backticks or tildes) are
    ignored so code comments do not split sections.
    """
    if not text:
        return []

    fenced = _fenced_line_ranges(text)
    headings = [m for m in _HEADING.finditer(text) if not _inside_ranges(m.start(), fenced)]
    if not headings:
        # Auto-fallback to reStructuredText underline headings when no ATX headings exist.
        rst_sections = parse_rst_sections(text)
        if len(rst_sections) > 1 or (rst_sections and rst_sections[0].heading is not None):
            return rst_sections
        start, end = _trimmed_bounds(text, 0, len(text))
        if start == end:
            return []
        value = text[start:end]
        return [
            SectionBlock(
                "Document", None, None, None, None,
                value, start, end, value, start, end,
            )
        ]

    sections: list[SectionBlock] = []
    preamble_start, preamble_end = _trimmed_bounds(text, 0, headings[0].start())
    if preamble_start < preamble_end:
        value = text[preamble_start:preamble_end]
        sections.append(
            SectionBlock(
                "Document", None, None, None, None,
                value, preamble_start, preamble_end,
                value, preamble_start, preamble_end,
            )
        )

    # Each stack entry is (heading level, path label).
    stack: list[tuple[int, str]] = []
    sibling_counts: dict[tuple[tuple[str, ...], str], int] = defaultdict(int)

    for index, match in enumerate(headings):
        level = len(match.group("marks"))
        title = match.group("title").strip()
        while stack and stack[-1][0] >= level:
            stack.pop()

        parent_path = tuple(label for _, label in stack)
        key = (parent_path, title)
        sibling_counts[key] += 1
        occurrence = sibling_counts[key]
        label = title if occurrence == 1 else f"{title} [{occurrence}]"
        stack.append((level, label))
        section_path = " > ".join(item for _, item in stack)

        body_start = match.end()
        if text.startswith("\r\n", body_start):
            body_start += 2
        elif text.startswith("\n", body_start) or text.startswith("\r", body_start):
            body_start += 1
        body_end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        start, end = _trimmed_bounds(text, body_start, body_end)
        body = text[start:end]

        sections.append(
            SectionBlock(
                section_path=section_path,
                heading=title,
                heading_line=match.group(0),
                heading_start=match.start(),
                heading_end=match.end(),
                text=body,
                start_offset=start,
                end_offset=end,
                verbatim_text=text[match.start():body_end],
                verbatim_start=match.start(),
                verbatim_end=body_end,
            )
        )

    return sections


def _trimmed_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    return start, end
