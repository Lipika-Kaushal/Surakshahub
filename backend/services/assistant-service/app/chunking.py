"""Split a policy wording into clauses (the unit of retrieval and citation).

Accepted input is plain text or Markdown. A new clause starts at:
  * a Markdown heading (``## 4.2 Waiting Periods``), or
  * a line that begins with a section number (``4.2 Waiting Periods``, ``Section 4.2 ...``,
    ``4.2.1 Cataract is covered after 24 months.``).
A short numbered line without a final full stop is a heading; otherwise it is clause text.
A bare top-level number (no dot, no "Section" word) only starts a section when it continues the
numbering (1 -> 2 -> 3); a leading zero never does. This keeps PDF table rows and dates such as
"18 to 65 years" or "01 December 2026" inside the clause text.
Clauses without their own heading inherit the nearest ancestor heading (4.2.1 -> 4.2 -> 4).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_CLAUSE_CHARS = 1800
_HEADING_TRIM = " -:" + chr(0x2013) + chr(0x2014)  # en dash, em dash
_TOP_LEVEL_STEP = 2  # a bare number may skip at most one section (1 -> 3)
_MD_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(?P<rest>.+?)\s*#*\s*$")
_NUMBERED = re.compile(
    r"^\s*(?:(?:section|clause|article)\s+)?(?P<ref>\d{1,3}(?:\.\d{1,3}){0,4})[.)]?\s+(?P<rest>\S.*)$",
    re.IGNORECASE,
)
_REF_ONLY = re.compile(
    r"^(?:(?:section|clause|article)\s+)?(?P<ref>\d{1,3}(?:\.\d{1,3}){0,4})[.)]?\s*(?P<rest>.*)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class ParsedClause:
    ordinal: int
    section_ref: str
    heading: str
    text: str

    @property
    def label(self) -> str:
        if self.section_ref and self.heading:
            return f"Section {self.section_ref}, {self.heading}"
        if self.section_ref:
            return f"Section {self.section_ref}"
        return self.heading or "General"


def _is_heading_text(rest: str) -> bool:
    return len(rest) <= 100 and not rest.rstrip().endswith((".", ";", ":", ","))


def _ancestor_heading(ref: str, headings: dict[str, str]) -> str:
    parts = ref.split(".")
    while parts:
        found = headings.get(".".join(parts))
        if found:
            return found
        parts.pop()
    return ""


def _top(ref: str) -> int:
    return int(ref.split(".", 1)[0])


def _plausible_ref(ref: str, raw: str, last_top: int) -> bool:
    """Is this numbered line a real section start, not a table row or a date?"""
    if any(len(part) > 1 and part.startswith("0") for part in ref.split(".")):
        return False
    if "." in ref or re.match(r"^\s*(?:section|clause|article)\b", raw, re.IGNORECASE):
        return True
    return last_top < _top(ref) <= last_top + _TOP_LEVEL_STEP


def _section_start(raw: str, last_top: int) -> re.Match[str] | None:
    numbered = _NUMBERED.match(raw)
    if numbered and _plausible_ref(numbered.group("ref"), raw, last_top):
        return numbered
    return None


def _split_long(text: str) -> list[str]:
    if len(text) <= MAX_CLAUSE_CHARS:
        return [text]
    pieces: list[str] = []
    current = ""
    for raw_para in re.split(r"\n\s*\n", text):
        remaining = raw_para.strip()
        if not remaining:
            continue
        while len(remaining) > MAX_CLAUSE_CHARS:  # one huge paragraph: hard split on sentences
            cut = remaining.rfind(". ", 0, MAX_CLAUSE_CHARS)
            cut = cut + 1 if cut > 0 else MAX_CLAUSE_CHARS
            if current:
                pieces.append(current)
                current = ""
            pieces.append(remaining[:cut].strip())
            remaining = remaining[cut:].strip()
        para = remaining
        if current and len(current) + len(para) + 2 > MAX_CLAUSE_CHARS:
            pieces.append(current)
            current = para
        else:
            current = f"{current}\n\n{para}" if current else para
    if current:
        pieces.append(current)
    return pieces


def split_into_clauses(content: str) -> list[ParsedClause]:
    headings: dict[str, str] = {}
    blocks: list[tuple[str, str, list[str]]] = []  # (ref, own heading, body lines)
    ref, heading = "", ""
    last_top = 0
    body: list[str] = []

    def flush() -> None:
        if any(line.strip() for line in body):
            blocks.append((ref, heading, list(body)))

    for raw in content.replace("\r\n", "\n").split("\n"):
        md = _MD_HEADING.match(raw)
        numbered = None if md else _section_start(raw, last_top)
        if md:
            flush()
            inner = _REF_ONLY.match(md.group("rest").strip())
            if inner and inner.group("ref"):
                ref, heading = inner.group("ref"), inner.group("rest").strip(_HEADING_TRIM)
            else:
                ref, heading = "", md.group("rest").strip()
            if ref and heading:
                headings[ref] = heading
            last_top = max(last_top, _top(ref)) if ref else last_top
            body = []
        elif numbered:
            flush()
            ref = numbered.group("ref")
            last_top = max(last_top, _top(ref))
            rest = numbered.group("rest").strip()
            if _is_heading_text(rest):
                heading, body = rest.strip(_HEADING_TRIM), []
                headings[ref] = heading
            else:
                heading, body = "", [rest]
        else:
            body.append(raw)
    flush()

    clauses: list[ParsedClause] = []
    for block_ref, own_heading, lines in blocks:
        text = "\n".join(lines).strip()
        text = re.sub(r"\n{3,}", "\n\n", text)
        label_heading = own_heading or (_ancestor_heading(block_ref, headings) if block_ref else "")
        if not block_ref and not label_heading and not clauses:
            label_heading = "Preamble"
        for piece in _split_long(text):
            clauses.append(
                ParsedClause(
                    ordinal=len(clauses),
                    section_ref=block_ref,
                    heading=label_heading[:200],
                    text=piece,
                )
            )
    return clauses
