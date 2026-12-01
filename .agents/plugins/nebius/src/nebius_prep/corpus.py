"""Dynamic Markdown reference corpus scanner for Nebius study materials."""

import re
from pathlib import Path
from typing import cast

import yaml

from nebius_prep.models import (
    CodeSnippet,
    CorpusSnapshot,
    InterviewerTrap,
    MarkdownTable,
    ReferenceDocument,
    ReferenceSection,
    TableClassification,
)


DEFAULT_REFERENCES_DIR: Path = (
    Path(__file__).resolve().parents[2] / "skills" / "nebius-practice" / "references"
)

_FRONTMATTER_DELIMITER = "---"
_MIN_TABLE_ROWS = 2
_MAX_SUMMARY_CHARS = 320

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_FENCE_OPEN_RE = re.compile(r"^(`{3,}|~{3,})([^\s`~]*).*$")
_BASE64_IMAGE_DEF_RE = re.compile(r"^\[image\d+\]:\s*<data:image/", re.IGNORECASE)
_IMAGE_REF_RE = re.compile(r"!\[[^\]]*\]\[[^\]]*\]")
_SLUG_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")
_TABLE_SEPARATOR_CELL_RE = re.compile(r"^:?-{2,}:?$")

_INLINE_TRAP_RE = re.compile(
    r"\*\*Interviewer Follow-Up Trap(?:\s*\d+)?\s*:?\s*([^*]*)\*\*\s*"
    r"(?:\*\"?([^*\n]+?)\"?\*)?\s*"
    r"(?:\*\*Answer\s*:?\*\*\s*(.+))?$",
    re.IGNORECASE,
)
_LIST_TRAP_RE = re.compile(
    r"^(?:[-*]|\d+\.)\s+\*\*([^*]+?)\*\*\s*:?\s*(.+)$",
)

_COMMAND_HEADER_TOKENS: tuple[str, ...] = (
    "command",
    "invocation",
    "cli",
    "expected failure signature",
    "target fields",
)
_FAILURE_HEADER_TOKENS: tuple[str, ...] = (
    "failure",
    "fault",
    "xid",
    "bottleneck",
    "hazard",
    "root cause",
    "remediation",
    "recovery",
    "pitfall",
    "mitigation",
)


def _unescape_gdoc_markdown(text: str) -> str:
    """Normalizes escaped punctuation artifacts from Google Docs exports.

    Args:
        text: Raw Markdown fragment.

    Returns:
        Cleaned single-spaced text fragment.
    """
    cleaned = (
        text
        .replace(r"\-\>", "->")
        .replace(r"\->", "->")
        .replace(r"\+", "+")
        .replace(r"\#", "#")
        .replace(r"\_", "_")
        .replace(r"\=", "=")
        .replace(r"\.", ".")
        .replace(r"\(", "(")
        .replace(r"\)", ")")
    )
    return " ".join(cleaned.split())


def _slugify(text: str) -> str:
    """Converts a heading title into a deterministic kebab-case identifier.

    Args:
        text: Cleaned heading string.

    Returns:
        Lowercase kebab-case slug, or ``section`` when empty.
    """
    slug = _SLUG_NON_ALNUM_RE.sub("-", text.lower()).strip("-")
    return slug or "section"


def _split_frontmatter(lines: list[str]) -> tuple[dict[str, object], int]:
    """Parses optional YAML frontmatter from the start of a Markdown line list.

    Args:
        lines: Full document lines without trailing newline characters.

    Returns:
        Tuple of ``(frontmatter_dict, body_start_index)``.
    """
    if not lines or lines[0].strip() != _FRONTMATTER_DELIMITER:
        return {}, 0

    closing_idx: int | None = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == _FRONTMATTER_DELIMITER:
            closing_idx = idx
            break

    if closing_idx is None:
        return {}, 0

    raw_yaml = "\n".join(lines[1:closing_idx])
    try:
        parsed: object = yaml.safe_load(raw_yaml)
    except yaml.YAMLError:
        return {}, closing_idx + 1

    if isinstance(parsed, dict):
        typed_map = {
            str(key): val for key, val in cast("dict[object, object]", parsed).items()
        }
        return typed_map, closing_idx + 1
    return {}, closing_idx + 1


def _scan_fenced_blocks(
    lines: list[str],
    start_idx: int,
) -> tuple[list[bool], list[CodeSnippet]]:
    """Marks fenced code lines and extracts structured ``CodeSnippet`` objects.

    Args:
        lines: Document lines with base64 definitions stripped.
        start_idx: Zero-based index where Markdown body starts after frontmatter.

    Returns:
        Tuple of ``(in_fence_mask, extracted_snippets)``.
    """
    in_fence = [False] * len(lines)
    snippets: list[CodeSnippet] = []
    active_marker: str | None = None
    active_lang = "text"
    active_start = 0
    buffer: list[str] = []

    for idx in range(start_idx, len(lines)):
        stripped = lines[idx].strip()
        if active_marker is None:
            match = _FENCE_OPEN_RE.match(stripped)
            if match is not None:
                active_marker = match.group(1)
                raw_lang = match.group(2).strip().lower()
                active_lang = raw_lang or "text"
                active_start = idx + 1
                buffer = []
                in_fence[idx] = True
        else:
            in_fence[idx] = True
            fence_char = active_marker[0]
            if stripped.startswith(active_marker) and not stripped.strip(fence_char):
                snippets.append(
                    CodeSnippet(
                        language=active_lang,
                        code="\n".join(buffer),
                        line_start=active_start,
                    )
                )
                active_marker = None
                buffer = []
            else:
                buffer.append(lines[idx])

    return in_fence, snippets


def _split_table_row(line: str) -> tuple[str, ...]:
    """Splits a pipe-delimited GFM table row into cleaned cell values.

    Args:
        line: Single Markdown table line.

    Returns:
        Tuple of cleaned cell texts.
    """
    trimmed = line.strip().removeprefix("|").removesuffix("|")
    raw_cells = re.split(r"(?<!\\)\|", trimmed)
    return tuple(_unescape_gdoc_markdown(cell.strip()) for cell in raw_cells)


def _is_separator_row(cells: tuple[str, ...]) -> bool:
    """Checks whether parsed table cells form a GFM alignment separator row.

    Args:
        cells: Candidate separator cells.

    Returns:
        ``True`` if all cells are non-empty colon/dash alignment markers.
    """
    return bool(cells) and all(
        _TABLE_SEPARATOR_CELL_RE.match(cell.replace(" ", "")) is not None
        for cell in cells
    )


def _classify_table(headers: tuple[str, ...]) -> TableClassification:
    """Classifies a GFM table into command-output, failure-matrix, or general.

    Args:
        headers: Cleaned column header strings.

    Returns:
        Semantic classification label for the table.
    """
    joined = " | ".join(header.lower() for header in headers)
    if any(token in joined for token in _COMMAND_HEADER_TOKENS) or (
        "tool" in joined and ("output" in joined or "signature" in joined)
    ):
        return "command_output"
    if any(token in joined for token in _FAILURE_HEADER_TOKENS):
        return "failure_matrix"
    return "general"


def _extract_tables_in_range(
    lines: list[str],
    in_fence: list[bool],
    start_idx: int,
    end_idx: int,
) -> tuple[MarkdownTable, ...]:
    """Extracts GFM tables within ``lines[start_idx:end_idx]`` outside code fences.

    Args:
        lines: Document lines.
        in_fence: Boolean mask marking fenced code lines.
        start_idx: Inclusive zero-based slice start.
        end_idx: Exclusive zero-based slice end.

    Returns:
        Tuple of extracted ``MarkdownTable`` objects.
    """
    tables: list[MarkdownTable] = []
    idx = start_idx
    while idx < end_idx:
        if in_fence[idx] or "|" not in lines[idx]:
            idx += 1
            continue

        block_start = idx
        block_lines: list[str] = []
        while (
            idx < end_idx
            and not in_fence[idx]
            and "|" in lines[idx]
            and lines[idx].strip()
        ):
            block_lines.append(lines[idx])
            idx += 1

        if len(block_lines) < _MIN_TABLE_ROWS:
            continue

        header_cells = _split_table_row(block_lines[0])
        sep_cells = _split_table_row(block_lines[1])
        if len(header_cells) < _MIN_TABLE_ROWS or not _is_separator_row(sep_cells):
            continue

        data_rows = tuple(_split_table_row(row_line) for row_line in block_lines[2:])
        tables.append(
            MarkdownTable(
                headers=header_cells,
                rows=data_rows,
                classification=_classify_table(header_cells),
                line_start=block_start + 1,
            )
        )

    return tuple(tables)


def _split_question_and_answer(body: str) -> tuple[str, str]:
    """Splits a combined trap paragraph into question and answer components.

    Args:
        body: Cleaned trap body text containing a question and explanation.

    Returns:
        Tuple of ``(question, answer_summary)``.
    """
    answer_split = re.split(
        r"\*\*Answer\s*:?\*\*|\bAnswer\s*:",
        body,
        maxsplit=1,
        flags=re.IGNORECASE,
    )
    if len(answer_split) == _MIN_TABLE_ROWS:
        raw_q = answer_split[0].strip(" *\"'")
        raw_a = answer_split[1].strip(" *")
        return _unescape_gdoc_markdown(raw_q), _unescape_gdoc_markdown(raw_a)

    qmark_pos = body.find("?")
    if qmark_pos != -1:
        raw_q = body[: qmark_pos + 1].strip(" *\"'")
        raw_a = body[qmark_pos + 1 :].strip(" *:-")
        return _unescape_gdoc_markdown(raw_q), _unescape_gdoc_markdown(raw_a)

    cleaned = _unescape_gdoc_markdown(body.strip(" *"))
    return cleaned, ""


def _extract_traps_in_range(
    lines: list[str],
    in_fence: list[bool],
    start_idx: int,
    end_idx: int,
    heading: str,
) -> tuple[InterviewerTrap, ...]:
    """Extracts interviewer follow-up traps from inline markers or trap sections.

    Args:
        lines: Document lines.
        in_fence: Boolean mask marking fenced code lines.
        start_idx: Inclusive zero-based start index.
        end_idx: Exclusive zero-based end index.
        heading: Cleaned heading of the enclosing section.

    Returns:
        Deduplicated tuple of ``InterviewerTrap`` instances.
    """
    traps: list[InterviewerTrap] = []
    seen_keys: set[str] = set()
    is_trap_section = "trap" in heading.lower()

    for idx in range(start_idx, end_idx):
        if in_fence[idx]:
            continue
        stripped = lines[idx].strip()
        if not stripped or stripped.startswith("|"):
            continue

        inline_match = _INLINE_TRAP_RE.search(stripped)
        if inline_match is not None:
            raw_title = inline_match.group(1).strip(" :-*") or heading
            remainder = stripped[inline_match.start(1) + len(inline_match.group(1)) :]
            remainder = re.sub(r"^\*\* ?", "", remainder)
            question, answer = _split_question_and_answer(remainder)
            dedup_key = f"{raw_title.lower()}::{question[:48].lower()}"
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                traps.append(
                    InterviewerTrap(
                        title=_unescape_gdoc_markdown(raw_title),
                        question=question,
                        answer_summary=answer,
                        source_heading=heading,
                    )
                )
            continue

        if is_trap_section:
            list_match = _LIST_TRAP_RE.match(stripped)
            if list_match is not None:
                raw_title = _unescape_gdoc_markdown(list_match.group(1).strip(" :"))
                question, answer = _split_question_and_answer(list_match.group(2))
                dedup_key = f"{raw_title.lower()}::{question[:48].lower()}"
                if dedup_key not in seen_keys:
                    seen_keys.add(dedup_key)
                    traps.append(
                        InterviewerTrap(
                            title=raw_title,
                            question=question,
                            answer_summary=answer,
                            source_heading=heading,
                        )
                    )

    return tuple(traps)


def _summarize_section_prose(
    lines: list[str],
    in_fence: list[bool],
    start_idx: int,
    end_idx: int,
) -> str:
    """Extracts the opening technical summary paragraph for a Markdown section.

    Args:
        lines: Document lines.
        in_fence: Boolean mask marking fenced code lines.
        start_idx: Inclusive zero-based start index after heading line.
        end_idx: Exclusive zero-based end index before next heading.

    Returns:
        Truncated single-line summary string.
    """
    prose_parts: list[str] = []
    for idx in range(start_idx, end_idx):
        if in_fence[idx]:
            if prose_parts:
                break
            continue
        stripped = _IMAGE_REF_RE.sub("", lines[idx]).strip()
        if not stripped:
            if prose_parts:
                break
            continue
        if stripped.startswith(("|", "<!--", "---")):
            if prose_parts:
                break
            continue
        prose_parts.append(_unescape_gdoc_markdown(stripped))
        if sum(len(part) for part in prose_parts) >= _MAX_SUMMARY_CHARS:
            break

    joined = " ".join(prose_parts)
    if len(joined) > _MAX_SUMMARY_CHARS:
        return f"{joined[: _MAX_SUMMARY_CHARS - 3].rstrip()}..."
    return joined


def _build_sections(
    clean_lines: list[str],
    in_fence: list[bool],
    all_snippets: list[CodeSnippet],
    body_start: int,
    fallback_stem: str,
) -> tuple[list[tuple[int, int, str]], tuple[ReferenceSection, ...]]:
    """Extracts ATX headings and builds ordered ``ReferenceSection`` objects.

    Args:
        clean_lines: Document lines with base64 definitions stripped.
        in_fence: Boolean mask marking fenced code lines.
        all_snippets: Extracted fenced code snippets across the document.
        body_start: Zero-based body start index after frontmatter.
        fallback_stem: Fallback section name when no ATX headings exist.

    Returns:
        Tuple of ``(headings, sections)``.
    """
    headings: list[tuple[int, int, str]] = []
    for idx in range(body_start, len(clean_lines)):
        if not in_fence[idx]:
            match = _HEADING_RE.match(clean_lines[idx])
            if match is not None:
                raw_heading = match.group(2).strip().strip("*").strip()
                headings.append((
                    idx,
                    len(match.group(1)),
                    _unescape_gdoc_markdown(raw_heading),
                ))

    if not headings:
        return headings, (
            ReferenceSection(
                section_id=_slugify(fallback_stem),
                heading=fallback_stem,
                level=1,
                line_start=max(1, body_start + 1),
                line_end=max(1, len(clean_lines)),
                summary=_summarize_section_prose(
                    clean_lines, in_fence, body_start, len(clean_lines)
                ),
                tables=_extract_tables_in_range(
                    clean_lines, in_fence, body_start, len(clean_lines)
                ),
                code_snippets=tuple(all_snippets),
                interviewer_traps=_extract_traps_in_range(
                    clean_lines,
                    in_fence,
                    body_start,
                    len(clean_lines),
                    fallback_stem,
                ),
            ),
        )

    sections: list[ReferenceSection] = []
    seen_slugs: dict[str, int] = {}
    for h_pos, (line_idx, level, heading_text) in enumerate(headings):
        next_idx = (
            headings[h_pos + 1][0] if h_pos + 1 < len(headings) else len(clean_lines)
        )
        base_slug = _slugify(heading_text)
        occurrence = seen_slugs.get(base_slug, 0) + 1
        seen_slugs[base_slug] = occurrence
        section_id = base_slug if occurrence == 1 else f"{base_slug}-{occurrence}"

        sections.append(
            ReferenceSection(
                section_id=section_id,
                heading=heading_text,
                level=level,
                line_start=line_idx + 1,
                line_end=max(line_idx + 1, next_idx),
                summary=_summarize_section_prose(
                    clean_lines, in_fence, line_idx + 1, next_idx
                ),
                tables=_extract_tables_in_range(
                    clean_lines, in_fence, line_idx + 1, next_idx
                ),
                code_snippets=tuple(
                    snip
                    for snip in all_snippets
                    if (line_idx + 1) <= snip.line_start <= next_idx
                ),
                interviewer_traps=_extract_traps_in_range(
                    clean_lines,
                    in_fence,
                    line_idx + 1,
                    next_idx,
                    heading_text,
                ),
            )
        )
    return headings, tuple(sections)


def parse_reference_file(path: Path) -> ReferenceDocument:
    """Parses a single Markdown reference file into structured study artifacts.

    Args:
        path: Path to a ``.md`` file on disk.

    Returns:
        Parsed ``ReferenceDocument`` containing sections, tables, traps, and snippets.

    Raises:
        FileNotFoundError: If ``path`` does not exist on disk.
    """
    resolved = path.resolve()
    if not resolved.is_file():
        msg = f"Reference Markdown file does not exist: {resolved}"
        raise FileNotFoundError(msg)

    raw_bytes = resolved.read_bytes()
    clean_lines = [
        line
        for line in raw_bytes.decode("utf-8", errors="replace").splitlines()
        if _BASE64_IMAGE_DEF_RE.match(line.strip()) is None
    ]
    frontmatter, body_start = _split_frontmatter(clean_lines)
    in_fence, all_snippets = _scan_fenced_blocks(clean_lines, body_start)

    headings, sections = _build_sections(
        clean_lines,
        in_fence,
        all_snippets,
        body_start,
        resolved.stem,
    )
    fm_title = frontmatter.get("title")
    doc_title = (
        fm_title.strip()
        if isinstance(fm_title, str) and fm_title.strip()
        else (headings[0][2] if headings else resolved.stem)
    )
    all_tables = tuple(table for sec in sections for table in sec.tables)

    return ReferenceDocument(
        file_name=resolved.name,
        file_path=str(resolved),
        title=doc_title,
        frontmatter=frontmatter,
        byte_size=len(raw_bytes),
        sections=sections,
        command_tables=tuple(
            tbl for tbl in all_tables if tbl.classification == "command_output"
        ),
        failure_matrices=tuple(
            tbl for tbl in all_tables if tbl.classification == "failure_matrix"
        ),
        interviewer_traps=tuple(
            trap for sec in sections for trap in sec.interviewer_traps
        ),
        code_snippets=tuple(all_snippets),
    )


def scan_corpus(references_dir: Path | None = None) -> CorpusSnapshot:
    """Scans all ``*.md`` files inside a reference directory into a snapshot.

    Args:
        references_dir: Optional directory override; defaults to
            ``.agents/plugins/nebius/skills/nebius-practice/references``.

    Returns:
        Structured ``CorpusSnapshot`` across all discovered Markdown files.

    Raises:
        FileNotFoundError: If ``references_dir`` does not exist or is not a directory.
    """
    target_dir = (references_dir or DEFAULT_REFERENCES_DIR).resolve()
    if not target_dir.is_dir():
        msg = f"References directory does not exist: {target_dir}"
        raise FileNotFoundError(msg)

    md_files = sorted(path for path in target_dir.glob("*.md") if path.is_file())
    documents = tuple(parse_reference_file(md_file) for md_file in md_files)
    return CorpusSnapshot(
        references_dir=str(target_dir),
        documents=documents,
    )


def find_section(
    snapshot: CorpusSnapshot,
    query: str,
) -> tuple[ReferenceDocument, ReferenceSection]:
    """Locates a ``(document, section)`` pair by exact slug or heading substring.

    Args:
        snapshot: Previously scanned ``CorpusSnapshot``.
        query: Section slug or case-insensitive heading search phrase.

    Returns:
        Matching ``(ReferenceDocument, ReferenceSection)`` tuple.

    Raises:
        ValueError: If ``query`` is empty or matches no section in ``snapshot``.
    """
    normalized = query.strip().lower()
    if not normalized:
        msg = "Section query must not be empty."
        raise ValueError(msg)

    slug_query = _slugify(normalized)
    for doc in snapshot.documents:
        for sec in doc.sections:
            if sec.section_id in {normalized, slug_query}:
                return doc, sec

    for doc in snapshot.documents:
        for sec in doc.sections:
            if normalized in sec.heading.lower():
                return doc, sec

    msg = f"No section matching {query!r} found in {snapshot.references_dir}."
    raise ValueError(msg)
