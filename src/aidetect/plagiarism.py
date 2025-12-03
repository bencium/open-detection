from __future__ import annotations

import hashlib
import json
import logging
import pickle
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple, Union

import numpy as np

try:
    import faiss
    from sentence_transformers import SentenceTransformer
except ImportError:
    faiss = None
    SentenceTransformer = None

logger = logging.getLogger(__name__)


@dataclass
class Match:
    source_id: str
    similarity: float
    match_type: str  # 'semantic' or 'lexical'
    text_snippet: Optional[str] = None
    offsets: Tuple[int, int] | None = None


def _shingles(text: str, k: int = 5) -> List[str]:
    words = text.split()
    return [" ".join(words[i : i + k]) for i in range(max(0, len(words) - k + 1))]


def jaccard(a: Iterable[str], b: Iterable[str]) -> float:
    set_a, set_b = set(a), set(b)
    if not set_a or not set_b:
        return 0.0
    return len(set_a & set_b) / len(set_a | set_b)


class PlagiarismDetector:
    def __init__(self, index_dir: Union[str, Path], embedding_model: str = "BAAI/bge-large-en", device: str = "cpu"):
        self.index_dir = Path(index_dir)
        self.embedding_model_name = embedding_model
        self.device = device
        self.faiss_index = None
        self.doc_map: Dict[int, str] = {}  # ID -> Text/Source
        self.model = None
        
    def load_resources(self):
        """Loads the FAISS index and document mapping."""
        if not self.index_dir.exists():
            logger.warning(f"Index directory {self.index_dir} does not exist. Semantic search will be disabled.")
            return

        index_path = self.index_dir / "index.faiss"
        map_path = self.index_dir / "doc_map.pkl"

        if index_path.exists() and map_path.exists():
            if faiss:
                try:
                    self.faiss_index = faiss.read_index(str(index_path))
                    with open(map_path, "rb") as f:
                        self.doc_map = pickle.load(f)
                    logger.info(f"Loaded FAISS index with {self.faiss_index.ntotal} vectors.")
                except Exception as e:
                    logger.error(f"Failed to load FAISS index: {e}")
            else:
                logger.warning("FAISS not installed. Semantic search disabled.")
        
        if SentenceTransformer and not self.model:
            logger.info(f"Loading embedding model: {self.embedding_model_name}")
            self.model = SentenceTransformer(self.embedding_model_name, device=self.device)

    def search(self, text: str, top_k: int = 3, threshold: float = 0.7) -> List[Match]:
        matches = []
        
        # 1. Semantic Search (Dense)
        if self.faiss_index and self.model:
            embedding = self.model.encode([text])
            # FAISS expects float32
            embedding = np.array(embedding).astype("float32")
            faiss.normalize_L2(embedding) # Cosine similarity
            
            distances, indices = self.faiss_index.search(embedding, top_k)
            
            for dist, idx in zip(distances[0], indices[0]):
                if idx != -1 and dist >= threshold:
                    source_text = self.doc_map.get(idx, "Unknown Source")
                    # Use the first 100 chars as ID/Snippet for now
                    snippet = source_text[:100] + "..."
                    matches.append(Match(
                        source_id=f"doc_{idx}", # In real app, map this to filename
                        similarity=float(dist),
                        match_type="semantic",
                        text_snippet=source_text
                    ))

        # 2. Lexical Search (Sparse/Exact) - For demo, we check against the loaded doc_map 
        # In a real large-scale system, this would use MinHash LSH. 
        # Here we just iterate for the sake of the prototype if doc_map is small.
        target_shingles = set(_shingles(text, k=5))
        if target_shingles:
            for idx, doc_text in self.doc_map.items():
                doc_shingles = set(_shingles(doc_text, k=5))
                score = jaccard(target_shingles, doc_shingles)
                if score > 0.3: # Hardcoded lexical threshold for now
                    # Check if we already have this match from semantic search
                    if not any(m.text_snippet == doc_text for m in matches):
                         matches.append(Match(
                            source_id=f"doc_{idx}",
                            similarity=score,
                            match_type="lexical",
                            text_snippet=doc_text
                        ))

        return sorted(matches, key=lambda m: m.similarity, reverse=True)[:top_k]

# Legacy function wrapper for backward compatibility if needed, but CLI should update.
def detect_plagiarism(text: str, corpus: dict[str, str], k: int = 5) -> List[Match]:
    # Simple in-memory version from before
    target_shingles = _shingles(text, k=k)
    matches: List[Match] = []
    for doc_id, doc_text in corpus.items():
        score = jaccard(target_shingles, _shingles(doc_text, k=k))
        if score > 0:
            matches.append(Match(source_id=doc_id, similarity=score, match_type="lexical", offsets=None))
    return sorted(matches, key=lambda m: m.similarity, reverse=True)