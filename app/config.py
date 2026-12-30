"""Loads the shipping box catalogue from JSON."""

import json
import os
from pathlib import Path
from typing import List

from app.models import Box

DEFAULT_BOXES_PATH = Path(__file__).resolve().parent.parent / "data" / "boxes.json"


def load_boxes(path: str = None) -> List[Box]:
    """Read and validate available shipping boxes from data/boxes.json."""
    boxes_path = Path(path or os.environ.get("BOX_CATALOGUE_PATH") or DEFAULT_BOXES_PATH)
    with boxes_path.open("r", encoding="utf-8") as file:
        data = json.load(file)
    return [Box(**item) for item in data]
