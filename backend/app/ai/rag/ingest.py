import os
import re
from dataclasses import dataclass
from typing import List


@dataclass
class KnowledgeChunk:
    chunk_id: str
    title: str
    section: str
    source: str
    content: str


def clean_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_markdown_document(
    filename: str, raw_text: str, chunk_size: int = 550, overlap: int = 100
) -> List[KnowledgeChunk]:
    cleaned = clean_text(raw_text)
    lines = cleaned.split("\n")

    doc_title = filename
    source = "WeatherGPT Meteorological Knowledge Base"
    sections: List[tuple[str, str]] = []
    current_section = "Overview"
    buf: List[str] = []

    for line in lines:
        if line.startswith("# ") and doc_title == filename:
            doc_title = line[2:].strip()
            continue
        if line.lower().startswith("source:"):
            source = line.split(":", 1)[1].strip()
            continue
        if line.startswith("## ") or line.startswith("### "):
            if buf:
                sections.append((current_section, "\n".join(buf).strip()))
                buf = []
            current_section = line.lstrip("#").strip()
            continue
        buf.append(line)

    if buf:
        sections.append((current_section, "\n".join(buf).strip()))

    chunks: List[KnowledgeChunk] = []
    idx = 0
    for sec_title, sec_body in sections:
        if not sec_body:
            continue
        if len(sec_body) <= chunk_size:
            chunks.append(
                KnowledgeChunk(
                    chunk_id=f"{filename}#c{idx}",
                    title=doc_title,
                    section=sec_title,
                    source=source,
                    content=f"[{doc_title} — {sec_title}] {sec_body}",
                )
            )
            idx += 1
        else:
            start = 0
            while start < len(sec_body):
                end = min(len(sec_body), start + chunk_size)
                piece = sec_body[start:end].strip()
                if piece:
                    chunks.append(
                        KnowledgeChunk(
                            chunk_id=f"{filename}#c{idx}",
                            title=doc_title,
                            section=sec_title,
                            source=source,
                            content=f"[{doc_title} — {sec_title}] {piece}",
                        )
                    )
                    idx += 1
                if end == len(sec_body):
                    break
                start = max(start + 1, end - overlap)

    return chunks


def load_directory_chunks(docs_dir: str) -> List[KnowledgeChunk]:
    all_chunks: List[KnowledgeChunk] = []
    if not os.path.isdir(docs_dir):
        return all_chunks
    for fname in sorted(os.listdir(docs_dir)):
        if not fname.lower().endswith((".md", ".txt")):
            continue
        fpath = os.path.join(docs_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            raw = f.read()
        all_chunks.extend(chunk_markdown_document(fname, raw))
    return all_chunks
