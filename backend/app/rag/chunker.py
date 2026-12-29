# backend/app/rag/chunker.py
import re
from dataclasses import dataclass

from pypdf import PdfReader


@dataclass
class PolicyChunk:
    chunk_id: str
    source_file: str
    policy_section: str
    heading: str
    page_number: int
    text: str


POLICY_HEADER_RE = re.compile(
    r"^(?:SECTION\s+\d+.*|RETURN\s*&?\s*REFUND\s+POLICY.*|SHIPPING\s+POLICY.*|PRIVACY\s+POLICY.*|TERMS\s+(?:OF\s+(?:USE|SERVICE)|AND\s+CONDITIONS).*)$",
    re.IGNORECASE,
)

NUMBERED_HEADING_RE = re.compile(r"^(\d+(\.\d+)*)\s+[A-Z][A-Za-z\s,&/-]{2,60}$")


def _detect_heading(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None

    # A real heading should NOT end with sentence punctuation.
    # This prevents policy sentences written in ALL CAPS from being
    # mistaken for headings and stripped out of the chunk body.
    if stripped[-1] in ".!?;:":
        return None

    if POLICY_HEADER_RE.match(stripped):
        return stripped

    # Conservative ALL-CAPS detection: 2-8 words, no lowercase letters,
    # no digits-only line, no terminal punctuation (already checked above).
    if stripped.isupper() and 2 <= len(stripped.split()) <= 8:
        return stripped.title()

    if NUMBERED_HEADING_RE.match(stripped):
        return stripped

    return None


def chunk_policy_pdf(
    pdf_path: str,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[PolicyChunk]:
    reader = PdfReader(pdf_path)
    source_name = pdf_path.split("/")[-1]

    current_policy = "General Company Policy"
    current_heading = "Overview"
    chunks: list[PolicyChunk] = []
    idx = 0

    for page_num, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]

        buffer = ""
        for line in lines:
            detected = _detect_heading(line)
            if detected:
                # Flush current buffer before starting a new section
                if buffer.strip():
                    idx += 1
                    chunks.append(
                        PolicyChunk(
                            chunk_id=f"{source_name}-p{page_num}-c{idx}",
                            source_file=source_name,
                            policy_section=current_policy,
                            heading=current_heading,
                            page_number=page_num,
                            text=buffer.strip(),
                        )
                    )
                    buffer = ""

                current_heading = detected
                if any(
                    k in detected.upper()
                    for k in ("PRIVACY", "REFUND", "RETURN", "SHIPPING", "TERMS")
                ):
                    current_policy = detected

                # IMPORTANT: keep the heading line in the buffer so the
                # chunk text still carries it. Discarding it caused policy
                # rules written in ALL CAPS to disappear from the chunks.
                buffer = line
                continue

            candidate = f"{buffer} {line}".strip() if buffer else line
            if len(candidate) > max_chars and buffer:
                idx += 1
                chunks.append(
                    PolicyChunk(
                        chunk_id=f"{source_name}-p{page_num}-c{idx}",
                        source_file=source_name,
                        policy_section=current_policy,
                        heading=current_heading,
                        page_number=page_num,
                        text=buffer.strip(),
                    )
                )
                tail = buffer[-overlap_chars:] if overlap_chars > 0 else ""
                buffer = f"{tail} {line}".strip()
            else:
                buffer = candidate

        if buffer.strip():
            idx += 1
            chunks.append(
                PolicyChunk(
                    chunk_id=f"{source_name}-p{page_num}-c{idx}",
                    source_file=source_name,
                    policy_section=current_policy,
                    heading=current_heading,
                    page_number=page_num,
                    text=buffer.strip(),
                )
            )

    return chunks
