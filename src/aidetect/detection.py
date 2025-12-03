from dataclasses import dataclass
from typing import List

import numpy as np

try:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    import torch
except ImportError:  # pragma: no cover - optional dependency
    AutoModelForSequenceClassification = None
    AutoTokenizer = None
    torch = None


@dataclass
class SpanScore:
    span: str
    probability_ai: float


class Detector:
    def __init__(self, model_name: str, device: str = "cpu"):
        self.model_name = model_name
        self.device = device
        self.model = None
        self.tokenizer = None
        if AutoModelForSequenceClassification and AutoTokenizer:
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModelForSequenceClassification.from_pretrained(model_name)
            if torch and self.device == "cuda":
                self.model.to("cuda")

    def score(self, chunks: List[str]) -> List[SpanScore]:
        if not self.model:
            # Deterministic placeholder based on entropy heuristic.
            return [SpanScore(span=c, probability_ai=self._entropy_score(c)) for c in chunks]

        self.model.eval()
        scores: List[SpanScore] = []
        for chunk in chunks:
            inputs = self.tokenizer(chunk, return_tensors="pt", truncation=True)
            if torch and self.device == "cuda":
                inputs = {k: v.to("cuda") for k, v in inputs.items()}
            with torch.no_grad():
                logits = self.model(**inputs).logits
            prob_ai = logits.softmax(dim=-1)[0][1].item()
            scores.append(SpanScore(span=chunk, probability_ai=prob_ai))
        return scores

    @staticmethod
    def _entropy_score(text: str) -> float:
        # Toy heuristic: flatter word distribution => more AI-like.
        tokens = text.split()
        if not tokens:
            return 0.0
        _, counts = np.unique(tokens, return_counts=True)
        probs = counts / counts.sum()
        entropy = -(probs * np.log(probs)).sum()
        return float(min(1.0, entropy / 8))
