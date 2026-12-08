"""Embeddet die Chunks beider Quellen (Modell und Parameter aus konfiguration.yaml, L2-normalisiert).
Passagen ohne, Anfragen mit Instruction-Prefix.

Aufruf: python embedding.py [--determinism_check]"""

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from konfiguration import load_config, resolve_output

CFG = load_config()
MODEL_NAME = CFG["embedding"]["model"]
QUERY_INSTRUCTION = CFG["embedding"]["query_instruction"]
EMBEDDING_DIM = CFG["embedding"]["dim"]
SEED = CFG["embedding"]["seed"]
BATCH_SIZE = CFG["embedding"]["batch_size"]


def set_determinism(seed: int = SEED) -> None:
    """Setzt Seeds und deterministische Backends."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    # warn_only, weil nicht fuer jede Operation ein deterministischer Kernel existiert.
    torch.use_deterministic_algorithms(True, warn_only=True)


def load_model() -> SentenceTransformer:
    set_determinism()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_kwargs = {}
    try:
        import flash_attn  # noqa: F401

        model_kwargs["attn_implementation"] = "flash_attention_2"
        model_kwargs["torch_dtype"] = torch.bfloat16
    except ImportError:
        print(
            "[Hinweis] flash-attn nicht installiert - laeuft ohne. "
            "Fuer grosse Datenmengen auf GPU empfohlen.",
            file=sys.stderr,
        )

    model = SentenceTransformer(
        MODEL_NAME,
        device=device,
        model_kwargs=model_kwargs,
        truncate_dim=EMBEDDING_DIM,
    )
    model.eval()
    return model


def embed_passages(model: SentenceTransformer, texts: list[str]) -> np.ndarray:
    """Embeddet Dokument-Chunks OHNE Instruction-Prefix (Passagen-Seite)."""
    with torch.no_grad():
        embeddings = model.encode(
            texts,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=True,
        )
    return np.asarray(embeddings, dtype=np.float32)


def embed_queries(model: SentenceTransformer, queries: list[str]) -> np.ndarray:
    """Embeddet Anfragen mit Instruction-Prefix."""
    with torch.no_grad():
        embeddings = model.encode(
            queries,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            prompt=f"Instruct: {QUERY_INSTRUCTION}\nQuery:",
            show_progress_bar=True,
        )
    return np.asarray(embeddings, dtype=np.float32)


def run_determinism_check(model: SentenceTransformer, texts: list[str], n_repeats: int = 5) -> None:
    """Embeddet eine Stichprobe mehrfach und vergleicht die Ergebnisse."""
    sample = texts[: min(20, len(texts))]
    runs = [embed_passages(model, sample) for _ in range(n_repeats)]
    base = runs[0]
    print("\n--- Determinismus-Check ---")
    for i, run in enumerate(runs[1:], start=2):
        sims = np.sum(base * run, axis=1)  # bereits normalisiert -> Skalarprodukt = Cosine-Sim
        print(f"Durchlauf 1 vs. {i}: mean cos-sim = {sims.mean():.8f}, min = {sims.min():.8f}")
    print("Erwartung: alle Werte ~1.0 (Abweichung im Bereich numerischer Rundung).\n")


def embed_one_source(
    model: SentenceTransformer,
    input_path: Path,
    out_prefix: Path,
    quelle_label: str,
    determinism_check: bool = False,
) -> None:
    chunks = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(chunks, list) or not chunks:
        raise ValueError(f"Erwartet eine nicht-leere JSON-Liste in {input_path}.")
    for c in chunks:
        if "chunk_id" not in c or "text" not in c:
            raise ValueError(f"Chunk ohne 'chunk_id' oder 'text' in {input_path}: {c}")

    texts = [c["text"] for c in chunks]
    ids = [c["chunk_id"] for c in chunks]

    if determinism_check:
        run_determinism_check(model, texts)

    print(f"Embeddinge {len(texts)} Chunks aus {input_path} ({quelle_label}) ...")
    embeddings = embed_passages(model, texts)

    out_prefix.parent.mkdir(parents=True, exist_ok=True)
    np.save(f"{out_prefix}.npy", embeddings)
    Path(f"{out_prefix}_ids.json").write_text(json.dumps(ids, ensure_ascii=False, indent=2), encoding="utf-8")
    Path(f"{out_prefix}_meta.json").write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Fertig ({quelle_label}): {embeddings.shape[0]} Embeddings der Dimension "
        f"{embeddings.shape[1]} gespeichert unter {out_prefix}.npy\n"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--determinism_check",
        action="store_true",
        help="Einmaligen Reproduzierbarkeits-Check auf Quelle A durchfuehren (siehe Kapitel 3.6.3)",
    )
    args = parser.parse_args()

    print(f"Lade {MODEL_NAME} ...")
    model = load_model()

    input_a = CFG["_data_dir"] / CFG["output"]["chunks"]["quelle_a"]
    input_b = CFG["_data_dir"] / CFG["output"]["chunks"]["quelle_b"]
    prefix_a = CFG["_data_dir"] / CFG["output"]["embeddings"]["quelle_a_prefix"]
    prefix_b = CFG["_data_dir"] / CFG["output"]["embeddings"]["quelle_b_prefix"]

    embed_one_source(model, input_a, prefix_a, "Quelle A", determinism_check=args.determinism_check)
    embed_one_source(model, input_b, prefix_b, "Quelle B")


if __name__ == "__main__":
    main()