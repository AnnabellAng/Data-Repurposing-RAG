"""Laedt rag/konfiguration.yaml und loest die relativen Pfade auf."""

from pathlib import Path

import yaml

SRC_DIR = Path(__file__).resolve().parent
RAG_DIR = SRC_DIR.parent
CONFIG_PATH = RAG_DIR / "konfiguration.yaml"


def load_config() -> dict:
    """Laedt konfiguration.yaml und ergaenzt die absoluten Basispfade."""
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg["_rohdaten_dir"] = (SRC_DIR / cfg["rohdaten"]["ordner"]).resolve()
    cfg["_data_dir"] = (SRC_DIR / cfg["data_dir"]).resolve()

    return cfg


def resolve_output(cfg: dict, relative_path: str) -> Path:
    """Loest einen relativen Pfad aus 'output' absolut auf."""
    path = cfg["_data_dir"] / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    return path