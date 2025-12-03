import pathlib
from dataclasses import dataclass
from typing import Any, Dict

import yaml


@dataclass
class Config:
    raw: Dict[str, Any]

    @property
    def model(self) -> Dict[str, Any]:
        return self.raw.get("model", {})

    @property
    def thresholds(self) -> Dict[str, Any]:
        return self.raw.get("thresholds", {})

    @property
    def plagiarism(self) -> Dict[str, Any]:
        return self.raw.get("plagiarism", {})

    @property
    def api(self) -> Dict[str, Any]:
        return self.raw.get("api", {})

    @property
    def privacy(self) -> Dict[str, Any]:
        return self.raw.get("privacy", {})


def load_config(path: str | pathlib.Path) -> Config:
    path = pathlib.Path(path)
    with path.open() as f:
        data = yaml.safe_load(f) or {}
    return Config(raw=data)
