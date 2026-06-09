from pathlib import Path
import json
from typing import Iterable

from src.models.product_result import ProductResult


class JsonStore:
    def __init__(self, path: str = "data/results.json") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def write(self, results: Iterable[ProductResult]) -> Path:
        payload = [result.to_dict() for result in results]
        self.path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        return self.path
