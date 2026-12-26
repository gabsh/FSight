"""Splits a 10-K filing into chunks that follow the structure of the document."""
import re

from bs4 import BeautifulSoup

MAX_CHARS = 2200      # size of a chunk, header excluded
MAX_OVERLAP = 300     # a last sentence longer than this is not repeated
MIN_CHARS = 80

BLOCK_TAGS = ["p", "div", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6"]
HEADING = re.compile(r"^item\s*(\d{1,2}[a-c]?)\b\s*[.:\-–—|]*\s*(.*)$", re.IGNORECASE)
PAGE_NOISE = re.compile(
    r"^(\d{1,3}|table of contents|.{0,80}\|\s*(19|20)\d\d form 10-k\s*\|\s*\d{1,3})$",
    re.IGNORECASE,
)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z“\"(•])")


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _table_rows(table) -> list[str]:
    rows = []
    for tr in table.find_all("tr"):
        cells = [_clean(td.get_text(" ")) for td in tr.find_all(["td", "th"])]
        # Filings put "$", ")" and "%" in cells of their own.
        row = " | ".join(c for c in cells if c)
        row = re.sub(r"\$ \| ", "$", row)
        row = re.sub(r" \| (?=[%)])", "", row)
        row = re.sub(r"\( | (?=\))", lambda m: "(" if "(" in m.group() else "", row)
        if row:
            rows.append(row)
    return rows


def _blocks(html_content: bytes):
    """Yields ("text", paragraph) and ("table", rows) in document order."""
    soup = BeautifulSoup(html_content, "lxml")
    for tag in soup(["script", "style", "img", "ix:header"]):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display\s*:\s*none", re.IGNORECASE)):
        tag.decompose()

    # A table with a single row or a single column is layout, not data.
    tables = []
    for table in soup.find_all("table"):
        if table.find_parent("table"):
            continue
        rows = _table_rows(table)
        if len(rows) > 1 and any("|" in row for row in rows):
            table.replace_with(f"\n\x00{len(tables)}\n")
            tables.append(rows)
        else:
            table.replace_with("\n" + "\n".join(r.replace(" | ", " ") for r in rows) + "\n")

    # Break lines around blocks only: inline tags often cut words and sentences.
    for tag in soup.find_all(BLOCK_TAGS):
        tag.insert_before("\n")
        tag.append("\n")

    for line in soup.get_text().split("\n"):
        if line.startswith("\x00"):
            yield "table", tables[int(line[1:])]
            continue
        line = _clean(line)
        if line and not PAGE_NOISE.match(line):
            yield "text", line


def _split_long(text: str) -> list[str]:
    """Cuts a paragraph into sentences, and a huge sentence into words."""
    if len(text) <= MAX_CHARS:
        return [text]
    units = []
    for sentence in SENTENCE_END.split(text):
        while len(sentence) > MAX_CHARS:
            cut = sentence.rfind(" ", 0, MAX_CHARS)
            cut = cut if cut > 0 else MAX_CHARS
            units.append(sentence[:cut])
            sentence = sentence[cut:].strip()
        if sentence:
            units.append(sentence)
    return units


def _table_parts(rows: list[str]) -> list[str]:
    """Keeps a table whole, or repeats its first two rows in every part."""
    whole = "\n".join(rows)
    if len(whole) <= MAX_CHARS:
        return [whole]
    head, parts, current = rows[:2], [], rows[:2]
    for row in rows[2:]:
        if len(current) > len(head) and len("\n".join(current + [row])) > MAX_CHARS:
            parts.append("\n".join(current))
            current = list(head)
        current.append(row)
    parts.append("\n".join(current))
    return parts


def _is_caption(line: str) -> bool:
    return len(line) <= 120 and "\n" not in line and not line.endswith(".")


def parse_and_chunk(html_content: bytes) -> list[dict]:
    """Returns [{"text": ..., "section": ...}]. A chunk never spans two sections."""
    chunks, units, section, fresh = [], [], "", False

    def flush(overlap: bool):
        nonlocal units, fresh
        text = "\n".join(units)
        if fresh and len(text) >= MIN_CHARS:
            chunks.append({"text": text, "section": section})
        last = SENTENCE_END.split(units[-1])[-1] if units else ""
        units = [last] if overlap and fresh and len(last) <= MAX_OVERLAP else []
        fresh = False

    def add(unit: str):
        nonlocal units, fresh
        if units and len("\n".join(units + [unit])) > MAX_CHARS:
            flush(overlap=True)
            if units and len("\n".join(units + [unit])) > MAX_CHARS:
                units = []
        units.append(unit)
        fresh = True

    for kind, content in _blocks(html_content):
        if kind == "table":
            # Title and unit lines ("(in millions)") are repeated in every part.
            caption = []
            while units and len(caption) < 4 and _is_caption(units[-1]):
                caption.insert(0, units.pop())
            fresh = fresh and bool(units)
            for part in _table_parts(content):
                add("\n".join(caption + [part]))
            continue
        heading = HEADING.match(content) if len(content) <= 150 else None
        if heading:
            flush(overlap=False)
            number, title = heading.group(1).upper(), heading.group(2).strip(" .|")
            section = f"Item {number}. {title}".rstrip(". ") if title else f"Item {number}"
            continue
        for unit in _split_long(content):
            add(unit)
    flush(overlap=False)
    return chunks


def context_header(ticker: str, date: str, section: str) -> str:
    """Line added before a chunk so that its embedding knows where it comes from."""
    header = f"{ticker} 10-K filed {date}"
    return f"{header}, {section}" if section else header
