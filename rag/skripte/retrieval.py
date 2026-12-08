"""FAISS-Index (Inner Product) je Quelle und Top-k-Suche; die Indizes von A und B bleiben getrennt.
Voraussetzung: embedding.py ist gelaufen. Wird von experiment.py genutzt."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import faiss
import numpy as np

from konfiguration import load_config


@dataclass
class RetrievalIndex:
    """FAISS-Index einer Quelle mit den zugehoerigen Chunk-Metadaten."""

    quelle_label: str
    index: "faiss.Index"
    meta: list[dict]

    @classmethod
    def load(cls, cfg: dict, quelle_key: str) -> "RetrievalIndex":
        """Laedt Embeddings und Metadaten einer Quelle ('quelle_a' oder 'quelle_b')."""
        prefix = cfg["_data_dir"] / cfg["output"]["embeddings"][f"{quelle_key}_prefix"]
        npy_path = Path(f"{prefix}.npy")
        meta_path = Path(f"{prefix}_meta.json")

        if not npy_path.exists():
            raise FileNotFoundError(
                f"Embeddings nicht gefunden: {npy_path}. embedding.py schon gelaufen?"
            )
        if not meta_path.exists():
            raise FileNotFoundError(
                f"Meta-Datei nicht gefunden: {meta_path}. "
                "embedding.py legt sie automatisch neben der .npy-Datei an."
            )

        embeddings = np.load(npy_path).astype(np.float32)
        meta = json.loads(meta_path.read_text(encoding="utf-8"))

        if embeddings.shape[0] != len(meta):
            raise ValueError(
                f"{npy_path}: {embeddings.shape[0]} Embeddings, aber "
                f"{len(meta)} Meta-Eintraege -- Datenstand passt nicht zusammen."
            )

        # Embeddings sind L2-normalisiert, Inner Product = Cosine Similarity.
        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)

        label = "Quelle A" if quelle_key == "quelle_a" else "Quelle B"
        print(f"[retrieval] {label}: {index.ntotal} Chunks indexiert (dim={embeddings.shape[1]}).")
        return cls(quelle_label=label, index=index, meta=meta)

    def search(self, query_vec: np.ndarray, k: int) -> list[dict]:
        """Top-k-Treffer fuer einen normalisierten Anfragevektor."""
        q = np.asarray(query_vec, dtype=np.float32).reshape(1, -1)
        k = min(k, self.index.ntotal)
        scores, idxs = self.index.search(q, k)

        treffer = []
        for rank, (score, idx) in enumerate(zip(scores[0], idxs[0]), start=1):
            if idx < 0:  # faiss gibt -1 zurueck, wenn weniger als k Treffer existieren
                continue
            chunk = dict(self.meta[idx])
            chunk["score"] = float(score)
            chunk["rank"] = rank
            treffer.append(chunk)
        return treffer


def embed_query(model, query_text: str) -> np.ndarray:
    """Embeddet eine einzelne Anfrage (Wrapper um embed_queries)."""
    from embedding import embed_queries  # lokaler Import, um Zirkularitaet zu vermeiden

    return embed_queries(model, [query_text])[0]


def _demo() -> None:
    """Selbsttest: beide Indizes laden und eine Testfrage abfragen."""
    cfg = load_config()
    index_a = RetrievalIndex.load(cfg, "quelle_a")
    index_b = RetrievalIndex.load(cfg, "quelle_b")

    rng = np.random.default_rng(cfg["embedding"]["seed"])
    dummy_query = rng.normal(size=cfg["embedding"]["dim"]).astype(np.float32)
    dummy_query /= np.linalg.norm(dummy_query)

    for label, idx in [("A", index_a), ("B", index_b)]:
        treffer = idx.search(dummy_query, k=cfg["retrieval"]["top_k"])
        print(f"\nTop-{len(treffer)} Treffer in Quelle {label} (Zufallsvektor, nur Struktur-Test):")
        for t in treffer:
            print(f"  rank={t['rank']} score={t['score']:.4f} chunk_id={t.get('chunk_id')}")


if __name__ == "__main__":
    _demo()