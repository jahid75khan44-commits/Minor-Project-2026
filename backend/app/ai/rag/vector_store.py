import json
import os
import pickle
from typing import Any, Dict, List, Optional
import numpy as np
from scipy.sparse import hstack
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize
from app.core.config import settings
from app.core.logging import logger
from app.ai.rag.ingest import KnowledgeChunk, chunk_markdown_document, load_directory_chunks

try:
    import faiss  # type: ignore
    HAS_FAISS = True
except ImportError:
    HAS_FAISS = False

HINGLISH_SYNONYMS: Dict[str, str] = {
    "baarish": "rain rainfall wet monsoon umbrella flood",
    "barish": "rain rainfall wet monsoon umbrella flood",
    "barsat": "rain rainfall wet monsoon",
    "garmi": "heatwave heat temperature sun hydration",
    "loo": "heatwave hot wind hydration",
    "thand": "cold wave frost winter temperature",
    "thandi": "cold wave winter",
    "sheetlahar": "cold wave frost",
    "bijli": "lightning thunderstorm",
    "aandhi": "thunderstorm squall wind dust",
    "toofan": "thunderstorm cyclone storm wind",
    "kisan": "farmer agriculture crop irrigation",
    "kheti": "agriculture farming crop irrigation spraying",
    "fasal": "crop harvest agriculture",
    "sinchai": "irrigation water crop",
    "hawa": "wind gust speed",
    "kohra": "fog visibility driving",
    "dhund": "fog visibility mist",
    "pradushan": "air quality aqi pm2.5 pollution mask",
    "hawa ki gunvatta": "air quality aqi",
    "बारिश": "rain rainfall monsoon umbrella",
    "गर्मी": "heatwave heat temperature hydration",
    "लू": "heatwave hot wind",
    "ठंड": "cold wave winter",
    "बिजली": "lightning thunderstorm",
    "किसान": "farmer agriculture crop",
    "खेती": "agriculture farming crop",
    "प्रदूषण": "air quality aqi pollution",
    "कोहरा": "fog visibility",
}


def expand_multilingual_query(query: str) -> str:
    q_lower = query.lower()
    expansions = [query]
    for term, syn in HINGLISH_SYNONYMS.items():
        if term in q_lower:
            expansions.append(syn)
    return " ".join(expansions)


class VectorKnowledgeStore:
    def __init__(self, docs_dir: Optional[str] = None, store_dir: Optional[str] = None):
        default_docs = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "knowledge_docs"))
        self.docs_dir = docs_dir or default_docs
        self.store_dir = store_dir or settings.VECTOR_STORE_DIR
        self.chunks: List[KnowledgeChunk] = []
        self.word_vec: Optional[TfidfVectorizer] = None
        self.char_vec: Optional[TfidfVectorizer] = None
        self.matrix: Optional[np.ndarray] = None
        self.faiss_index: Any = None
        self.initialized = False

    def build_or_reload(self, force_rebuild: bool = False) -> int:
        os.makedirs(self.store_dir, exist_ok=True)
        index_path = os.path.join(self.store_dir, "rag_index.pkl")
        custom_docs_path = os.path.join(self.store_dir, "custom_docs.json")

        base_chunks = load_directory_chunks(self.docs_dir)
        custom_chunks: List[KnowledgeChunk] = []
        if os.path.exists(custom_docs_path):
            try:
                with open(custom_docs_path, "r", encoding="utf-8") as f:
                    custom_docs = json.load(f)
                for doc in custom_docs:
                    custom_chunks.extend(
                        chunk_markdown_document(doc["filename"], doc["content"])
                    )
            except Exception as exc:
                logger.warning("Could not load custom RAG docs: %s", exc)

        self.chunks = base_chunks + custom_chunks
        if not self.chunks:
            self.initialized = True
            return 0

        texts = [c.content for c in self.chunks]
        self.word_vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english")
        self.char_vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)

        w_mat = self.word_vec.fit_transform(texts)
        c_mat = self.char_vec.fit_transform(texts)
        combined = hstack([w_mat * 0.75, c_mat * 0.25])
        dense = normalize(combined).toarray().astype(np.float32)
        self.matrix = dense

        if HAS_FAISS:
            idx = faiss.IndexFlatIP(dense.shape[1])
            idx.add(dense)
            self.faiss_index = idx
        else:
            self.faiss_index = None

        try:
            with open(index_path, "wb") as f:
                pickle.dump(
                    {
                        "chunk_count": len(self.chunks),
                        "backend": "faiss" if HAS_FAISS else "numpy_cosine",
                    },
                    f,
                )
        except Exception as exc:
            logger.debug("RAG index metadata save skipped: %s", exc)

        self.initialized = True
        logger.info(
            "RAG vector store ready (%d chunks, backend=%s)",
            len(self.chunks),
            "faiss" if HAS_FAISS else "numpy_cosine",
        )
        return len(self.chunks)

    def ingest_document(self, title: str, content: str, source: str = "User Ingested Knowledge") -> int:
        os.makedirs(self.store_dir, exist_ok=True)
        custom_docs_path = os.path.join(self.store_dir, "custom_docs.json")
        docs = []
        if os.path.exists(custom_docs_path):
            try:
                with open(custom_docs_path, "r", encoding="utf-8") as f:
                    docs = json.load(f)
            except Exception:
                docs = []
        safe_name = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in title.lower())[:40]
        formatted = f"# {title}\nSource: {source}\n\n{content}"
        docs.append({"filename": f"custom_{safe_name}.md", "content": formatted})
        with open(custom_docs_path, "w", encoding="utf-8") as f:
            json.dump(docs, f, indent=2)
        return self.build_or_reload(force_rebuild=True)

    def search(self, query: str, top_k: int = 3, min_score: float = 0.06) -> List[Dict[str, Any]]:
        if not self.initialized:
            self.build_or_reload()
        if not self.chunks or self.matrix is None or self.word_vec is None or self.char_vec is None:
            return []

        expanded = expand_multilingual_query(query)
        w_q = self.word_vec.transform([expanded])
        c_q = self.char_vec.transform([expanded])
        q_vec = normalize(hstack([w_q * 0.75, c_q * 0.25])).toarray().astype(np.float32)

        if self.faiss_index is not None:
            scores_arr, idx_arr = self.faiss_index.search(q_vec, min(top_k, len(self.chunks)))
            pairs = list(zip(idx_arr[0].tolist(), scores_arr[0].tolist()))
        else:
            scores = (self.matrix @ q_vec.T).ravel()
            top_indices = np.argsort(scores)[::-1][:top_k]
            pairs = [(int(i), float(scores[i])) for i in top_indices]

        results: List[Dict[str, Any]] = []
        for idx, score in pairs:
            if idx < 0 or idx >= len(self.chunks):
                continue
            if score < min_score:
                continue
            chunk = self.chunks[idx]
            results.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "title": chunk.title,
                    "section": chunk.section,
                    "source": chunk.source,
                    "content": chunk.content,
                    "score": round(float(score), 4),
                }
            )
        return results
