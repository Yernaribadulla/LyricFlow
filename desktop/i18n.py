"""Shared interface translations; track names and lyrics are never translated."""

import json
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def dictionary():
    return json.loads(
        (Path(__file__).resolve().parents[1] / "extension/translations.json").read_text(encoding="utf-8")
    )


def translate(text: str, language: str) -> str:
    pair = dictionary().get(text)
    return pair[1 if language == "en" else 0] if pair else text
