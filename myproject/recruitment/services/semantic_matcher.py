"""
Semantic similarity between resume text and job description using
Sentence Transformers (all-MiniLM-L6-v2).

Beginner-friendly explanation of the AI part:
1. A "sentence transformer" is a pre-trained neural network that converts
   a piece of text into a list of numbers called an "embedding" (a vector).
2. Similar meanings produce vectors that point in similar directions.
3. We measure similarity with cosine similarity:
      1.0 = identical meaning direction
      0.0 = unrelated
4. We do NOT train any model. We download a small public model once and
   run inference (forward pass) only.
5. This gives a job-match signal that goes beyond exact keyword overlap.
"""

from typing import Optional, Tuple
import logging

logger = logging.getLogger(__name__)

_model = None
_model_load_error = None


def get_model():
    """Lazy-load the sentence-transformers model (once per process)."""
    global _model, _model_load_error
    if _model is not None:
        return _model
    if _model_load_error is not None:
        return None
    try:
        from sentence_transformers import SentenceTransformer
        # Small, fast, good quality model (~80MB)
        _model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
        logger.info("SentenceTransformer model loaded successfully")
        return _model
    except Exception as e:
        _model_load_error = str(e)
        logger.warning("Could not load SentenceTransformer: %s", e)
        return None


class SemanticMatcher:
    """Compute semantic similarity between two texts."""

    def __init__(self):
        self.model = get_model()

    def is_available(self) -> bool:
        return self.model is not None

    def similarity(self, text_a: str, text_b: str) -> float:
        """
        Returns cosine similarity in range [0, 1] (we clamp negative to 0).
        Falls back to a simple token-overlap score if the model is unavailable.
        """
        if not text_a or not text_b:
            return 0.0

        if self.model is not None:
            try:
                from sklearn.metrics.pairwise import cosine_similarity
                emb = self.model.encode([text_a[:8000], text_b[:8000]])  # truncate long texts
                sim = float(cosine_similarity([emb[0]], [emb[1]])[0][0])
                # Cosine can be slightly negative; map to [0, 1]
                return round(max(0.0, min(1.0, sim)), 4)
            except Exception as e:
                logger.warning("Semantic similarity failed: %s", e)

        # Fallback: Jaccard-like token overlap
        return self._token_overlap(text_a, text_b)

    def similarity_percent(self, text_a: str, text_b: str) -> float:
        return round(self.similarity(text_a, text_b) * 100, 1)

    @staticmethod
    def _token_overlap(a: str, b: str) -> float:
        ta = set(a.lower().split())
        tb = set(b.lower().split())
        if not ta or not tb:
            return 0.0
        inter = len(ta & tb)
        union = len(ta | tb)
        return inter / union if union else 0.0
