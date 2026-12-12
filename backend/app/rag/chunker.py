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


def _detect_heading(line: str) -> str | None:
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    if POLICY_HEADER_RE.match(stripped):
        return stripped
    # All-caps short lines or numbered headings like "1.1 Modification" or "Refunds (if applicable)"
    if stripped.isupper() and len(stripped.split()) >= 2:
        return stripped.title()
    if re.match(r"^(\d+(\.\d+)*)\s+[A-Z][A-Za-z\s,&/-]{2,60}$", stripped):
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
                if any(k in detected.upper() for k in ("PRIVACY", "REFUND", "RETURN", "SHIPPING", "TERMS")):
                    current_policy = detected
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