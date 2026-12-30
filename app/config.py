"""Catalogue loading and service configuration."""

import json
import os
from pathlib import Path
from typing import List, Optional

from app.exceptions import CatalogueConfigurationError
from app.models import BoxSpec, BoxType

DEFAULT_CATALOGUE_PATH = Path(__file__).resolve().parent.parent / "data" / "boxes.json"


def load_box_catalogue(path: Optional[Path] = None) -> List[BoxType]:
    """Load and validate the fixed shipping box catalogue from JSON.

    The path defaults to ``data/boxes.json`` and can be overridden via the
    ``BOX_CATALOGUE_PATH`` environment variable or the ``path`` argument.
    """
    env_path = os.environ.get("BOX_CATALOGUE_PATH")
    catalogue_path = Path(path) if path is not None else (
        Path(env_path) if env_path else DEFAULT_CATALOGUE_PATH
    )

    if not catalogue_path.exists():
        raise CatalogueConfigurationError(
            "Box catalogue file not found: {0}".format(catalogue_path)
        )

    try:
        raw_data = json.loads(catalogue_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CatalogueConfigurationError(
            "Failed to parse box catalogue at {0}: {1}".format(catalogue_path, exc)
        )

    if not isinstance(raw_data, list) or not raw_data:
        raise CatalogueConfigurationError(
            "Box catalogue must be a non-empty JSON array of box definitions."
        )

    boxes: List[BoxType] = []
    seen_names = set()
    for index, entry in enumerate(raw_data):
        try:
            spec = BoxSpec(**entry)
        except Exception as exc:
            raise CatalogueConfigurationError(
                "Invalid box definition at index {0}: {1}".format(index, exc)
            )
        if spec.name in seen_names:
            raise CatalogueConfigurationError(
                "Duplicate box name in catalogue: {0}".format(spec.name)
            )
        seen_names.add(spec.name)
        boxes.append(spec.to_domain())

    return boxes
