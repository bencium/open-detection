from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .detection import SpanScore
from .plagiarism import Match


@dataclass
class DetectionReport:
    text: str
    scores: List[SpanScore]
    matches: List[Match]
    threshold: float

    @property
    def recommendation(self) -> str:
        prob = max((s.probability_ai for s in self.scores), default=0.0)
        return "ai-like" if prob >= self.threshold else "human-like"

    def to_json(self) -> str:
        payload = {
            "recommendation": self.recommendation,
            "threshold": self.threshold,
            "spans": [s.__dict__ for s in self.scores],
            "matches": [m.__dict__ for m in self.matches],
        }
        return json.dumps(payload, indent=2)

    def to_html(self) -> str:
        # Minimal HTML placeholder; replace with templating later.
        max_prob = max((s.probability_ai for s in self.scores), default=0.0)
        body = ["<html><body>", f"<h3>Recommendation: {self.recommendation} (p={max_prob:.2f})</h3>"]
        body.append("<h4>AI span scores</h4><ul>")
        for s in self.scores:
            body.append(f"<li>{s.probability_ai:.2f}: {s.span[:160]}...</li>")
        body.append("</ul><h4>Plagiarism matches</h4><ul>")
        for m in self.matches:
            body.append(f"<li>{m.source_id} — {m.similarity:.2f}</li>")
        body.append("</ul></body></html>")
        return "\n".join(body)

    def write_html(self, path: str | Path) -> None:
        Path(path).write_text(self.to_html(), encoding="utf-8")

    def write_json(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")
