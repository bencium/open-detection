import pathlib
from typing import Iterable, List

from langdetect import detect


def read_text(path: str | pathlib.Path) -> str:
    p = pathlib.Path(path)
    suffix = p.suffix.lower()
    if suffix in {".txt", ".md"}:
        return p.read_text(encoding="utf-8", errors="ignore")
    # TODO: add docx/pdf extraction using python-docx / pdfminer when dependencies are added.
    raise ValueError(f"Unsupported file type: {suffix}")


def chunk_text(text: str, max_tokens: int = 8000, overlap: int = 200) -> List[str]:
    words = text.split()
    chunks: List[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + max_tokens)
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start = end - overlap
    return chunks


def detect_language(text: str) -> str:
    try:
        return detect(text)
    except Exception:
        return "unknown"


def normalize(text: str) -> str:
    # Placeholder for lowercasing, unicode folding, boilerplate removal.
    return " ".join(text.strip().split())
