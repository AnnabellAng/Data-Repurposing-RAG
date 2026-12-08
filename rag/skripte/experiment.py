"""Hauptexperiment: 66 Fragen x 3 Bedingungen (A, B, C ohne Kontext) x 5 Laeufe = 990 Antworten.

Aufruf: python experiment.py   (setzt einen abgebrochenen Lauf fort)
Ausgaben in rag/daten/05_experiment/: experiment_ergebnisse.jsonl, experiment_ergebnisse_meta.json, retrieval_log.jsonl"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

import requests

from konfiguration import load_config, resolve_output
from embedding import load_model
from generierung import _check_ollama_reachable, generate_all_runs, warmup_ollama
from retrieval import RetrievalIndex, embed_query

FRAGENKATALOG_PLATZHALTER = [
    {"frage_id": "DEMO_1", "frage": "How do I create an index on a jsonb column in PostgreSQL?"},
    {"frage_id": "DEMO_2", "frage": "What is the difference between VACUUM and VACUUM FULL?"},
]

# Bedingungskuerzel -> Schluessel in konfiguration.yaml (None = ohne Kontext)
BEDINGUNGEN = [("A", "quelle_a"), ("B", "quelle_b"), ("C", None)]


# --- Eingaben

def load_fragenkatalog(cfg: dict, demo: bool) -> list[dict]:
    if demo:
        print("[experiment] --demo aktiv: nutze 2 Platzhalterfragen statt echtem Fragenkatalog.")
        return FRAGENKATALOG_PLATZHALTER

    path = cfg["_data_dir"] / cfg["output"]["fragenkatalog"]
    if not path.exists():
        print(
            f"[experiment] Fragenkatalog nicht gefunden unter {path}.\n"
            "Zum Testen der Pipeline: python experiment.py --demo",
            file=sys.stderr,
        )
        sys.exit(1)
    fragen = json.loads(path.read_text(encoding="utf-8"))
    ids = [f["frage_id"] for f in fragen]
    if len(ids) != len(set(ids)):
        raise ValueError("Doppelte frage_id im Fragenkatalog.")
    return fragen


def _chunk_log(chunks: list[dict]) -> list[dict]:
    """Die fuer die Auswertung noetigen Felder je abgerufenem Chunk."""
    return [
        {
            "rank": c["rank"],
            "score": c["score"],
            "chunk_id": c.get("chunk_id"),
            # Ursprungsdokument (A: Datei-ID, B: Thread-ID) -> Parsons-Werte (3.5.3)
            "parent_id": c.get("parent_id"),
            "titel": c.get("titel"),
            "url": c.get("url"),
            "token_count": c.get("token_count"),
            "zeichen": len(c["text"]),
            "text": c["text"],
        }
        for c in chunks
    ]


# --- Lauf-Metadaten und Fortsetzen

def _ollama_version(cfg: dict) -> str | None:
    try:
        r = requests.get(f"{cfg['generation']['ollama_host']}/api/version", timeout=5)
        return r.json().get("version")
    except (requests.RequestException, ValueError):
        return None


def _einstellungen(cfg: dict, fragen: list[dict]) -> dict:
    """Alles, was das Ergebnis beeinflusst. Muss beim Fortsetzen identisch sein."""
    katalog = json.dumps(fragen, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return {
        "generation": cfg["generation"],
        "retrieval": cfg["retrieval"],
        "embedding_model": cfg["embedding"]["model"],
        "query_instruction": cfg["embedding"]["query_instruction"],
        "bedingungen": [b for b, _ in BEDINGUNGEN],
        "anzahl_fragen": len(fragen),
        "fragenkatalog_sha256": hashlib.sha256(katalog).hexdigest(),
    }


def _lade_vollstaendige_bloecke(out_path: Path, log_path: Path, n_runs: int) -> set[tuple[str, str]]:
    """Liest vorhandene Ergebnisse und behaelt nur vollstaendige Bloecke."""
    zeilen: list[dict] = []
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            try:
                zeilen.append(json.loads(line))
            except json.JSONDecodeError:
                pass  # z. B. halb geschriebene letzte Zeile nach Absturz
    runs = defaultdict(set)
    for z in zeilen:
        runs[(z["frage_id"], z["bedingung"])].add(z["run_idx"])
    fertig = {k for k, v in runs.items() if v == set(range(n_runs))}

    behalten = [z for z in zeilen if (z["frage_id"], z["bedingung"]) in fertig]
    verworfen = len(zeilen) - len(behalten)
    out_path.write_text("".join(json.dumps(z, ensure_ascii=False) + "\n" for z in behalten), encoding="utf-8")

    log_eintraege: list[dict] = []
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                continue
            if (e["frage_id"], e["bedingung"]) in fertig:
                log_eintraege.append(e)
    log_path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in log_eintraege), encoding="utf-8")

    print(f"[experiment] Fortsetzen: {len(fertig)} vollstaendige Bloecke uebernommen, "
          f"{verworfen} Zeilen aus unvollstaendigen Bloecken verworfen.")
    return fertig


# --- Zusammenfassung (aus den Dateien, damit sie auch nach Fortsetzen stimmt)

def _zusammenfassung(out_path: Path, log_path: Path) -> None:
    zeilen = [json.loads(l) for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    log = [json.loads(l) for l in log_path.read_text(encoding="utf-8").splitlines() if l.strip()]

    print("\n--- Zusammenfassung ---")
    print(f"{len(zeilen)} Antworten, {len({z['frage_id'] for z in zeilen})} Fragen.")
    for bedingung, _ in BEDINGUNGEN:
        zb = [z for z in zeilen if z["bedingung"] == bedingung]
        if not zb:
            continue
        c = Counter(z["done_reason"] for z in zb)
        tok = [z["antwort_tokens"] for z in zb if z.get("antwort_tokens") is not None]
        mittel = f"{sum(tok) / len(tok):.0f}" if tok else "?"
        print(f"Bedingung {bedingung}: n={len(zb)}, done_reason {dict(c)}, "
              f"abgeschnitten (length): {c.get('length', 0)}, mittlere Antwortlaenge {mittel} Tokens")
    for bedingung in ("A", "B"):
        lb = [e for e in log if e["bedingung"] == bedingung]
        if lb:
            z = [e["kontext_zeichen_chunks"] for e in lb]
            t = [e["kontext_tokens_chunks"] for e in lb if e.get("kontext_tokens_chunks") is not None]
            ttxt = f", {sum(t) / len(t):.0f} Tokens" if t else ""
            print(f"Mittlere Kontextlaenge {bedingung}: {sum(z) / len(z):.0f} Zeichen{ttxt} (n={len(lb)} Fragen)")

    warnungen = []
    for e in log:
        if not e.get("kontext_identisch", True):
            warnungen.append(f"{e['frage_id']}/{e['bedingung']}: Kontext zwischen Wiederholungen verschieden!")
    for z in zeilen:
        tag = f"{z['frage_id']}/{z['bedingung']}/run {z['run_idx']}"
        if z.get("think_tag_gefunden"):
            warnungen.append(f"{tag}: Thinking-Ausgabe gefunden.")
        if z.get("num_ctx_ueberschritten"):
            warnungen.append(f"{tag}: num_ctx erreicht -> Kontext evtl. abgeschnitten.")
    if warnungen:
        print(f"\n[WARNUNG] {len(warnungen)} Auffaelligkeiten:")
        for w in warnungen[:30]:
            print("  - " + w)
    else:
        print("Keine Auffaelligkeiten (Kontext identisch, kein Thinking, num_ctx nicht erreicht).")


# --- Hauptlauf

def run(limit: int | None, demo: bool, fortsetzen: bool = False, neu: bool = False) -> None:
    cfg = load_config()
    _check_ollama_reachable(cfg)

    fragen = load_fragenkatalog(cfg, demo=demo)
    if limit:
        fragen = fragen[:limit]

    if demo:
        out_path = resolve_output(cfg, "05_experiment/experiment_demo.jsonl")
        log_path = resolve_output(cfg, "05_experiment/retrieval_log_demo.jsonl")
        fortsetzen, neu = False, True
    else:
        out_path = resolve_output(cfg, cfg["output"]["experiment"])
        log_path = resolve_output(cfg, cfg["output"]["retrieval_log"])
    meta_path = out_path.with_name(out_path.stem + "_meta.json")

    n_runs = cfg["generation"]["n_runs"]
    einstellungen = _einstellungen(cfg, fragen)
    vorhanden = out_path.exists() and out_path.stat().st_size > 0

    # --- Schutz vor versehentlichem Ueberschreiben / Fortsetzen mit anderen Einstellungen ---
    if fortsetzen:
        if not meta_path.exists():
            sys.exit(f"[experiment] Kein {meta_path.name} gefunden -- nichts zum Fortsetzen. "
                     "Starte ohne --fortsetzen.")
        alt = json.loads(meta_path.read_text(encoding="utf-8"))
        if alt["einstellungen"] != einstellungen:
            unterschiede = [k for k in einstellungen if alt["einstellungen"].get(k) != einstellungen[k]]
            sys.exit(f"[experiment] Einstellungen haben sich seit dem Start geaendert ({unterschiede}). "
                     "Fortsetzen wuerde Ergebnisse mit unterschiedlichen Einstellungen mischen. "
                     "Einstellungen zuruecksetzen oder mit --neu komplett neu starten.")
        fertig = _lade_vollstaendige_bloecke(out_path, log_path, n_runs)
        meta = alt
        meta.setdefault("fortgesetzt", []).append(datetime.now().isoformat(timespec="seconds"))
    else:
        if vorhanden and not neu:
            sys.exit(f"[experiment] {out_path.name} enthaelt bereits Ergebnisse.\n"
                     "  --fortsetzen  nach einem Abbruch weitermachen\n"
                     "  --neu         alles verwerfen und neu starten")
        fertig = set()
        out_path.write_text("", encoding="utf-8")
        log_path.write_text("", encoding="utf-8")
        meta = {
            "gestartet": datetime.now().isoformat(timespec="seconds"),
            "ollama_version": _ollama_version(cfg),
            "einstellungen": einstellungen,
        }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    offen = [(item, b, q) for item in fragen for b, q in BEDINGUNGEN if (item["frage_id"], b) not in fertig]
    n_fragen = len(fragen)
    print(
        f"[experiment] {n_fragen} Fragen x {len(BEDINGUNGEN)} Bedingungen x {n_runs} Durchlaeufe "
        f"= {n_fragen * len(BEDINGUNGEN) * n_runs} Generierungen, davon offen: {len(offen) * n_runs}.\n"
        f"  Ergebnisse    -> {out_path}\n  Retrieval-Log -> {log_path}\n  Metadaten     -> {meta_path}"
    )
    if not offen:
        print("[experiment] Nichts mehr zu tun.")
        _zusammenfassung(out_path, log_path)
        return

    # Erst Qwen in Ollama laden, dann das Embedding-Modell (GPU-Speicher)
    warmup_ollama(cfg)

    print("[experiment] Lade Embedding-Modell fuer Query-Embedding ...")
    embed_model = load_model()

    indizes = {
        "quelle_a": RetrievalIndex.load(cfg, "quelle_a"),
        "quelle_b": RetrievalIndex.load(cfg, "quelle_b"),
    }
    top_k = cfg["retrieval"]["top_k"]

    t0 = time.time()
    # Anhaengen: bereits erledigte Bloecke stehen schon in den Dateien
    with open(out_path, "a", encoding="utf-8") as out_f, open(log_path, "a", encoding="utf-8") as log_f:
        for i, item in enumerate(fragen, start=1):
            frage_id = item["frage_id"]
            offene_bed = [(b, q) for b, q in BEDINGUNGEN if (frage_id, b) not in fertig]
            if not offene_bed:
                continue
            frage = item["frage"]
            frage_meta = {k: v for k, v in item.items() if k not in ("frage_id", "frage")}
            print(f"\n[{i}/{n_fragen}] {frage_id}: {frage}")

            query_vec = embed_query(embed_model, frage)

            for bedingung, quelle_key in offene_bed:
                chunks = indizes[quelle_key].search(query_vec, k=top_k) if quelle_key else None
                results = generate_all_runs(frage, chunks, cfg)

                # Pruefung: identischer Kontext ueber alle Wiederholungen (4.5.2)
                kontext_identisch = len({r.kontext_hash for r in results}) == 1

                # Erst den kompletten Block zusammenbauen, dann am Stueck schreiben
                block = []
                for r in results:
                    block.append(json.dumps({
                        "frage_id": frage_id,
                        "frage": frage,
                        "frage_meta": frage_meta,
                        "bedingung": bedingung,
                        "quelle": quelle_key or "ohne_kontext",
                        "run_idx": r.run_idx,
                        "seed": r.seed,
                        "antwort": r.antwort,
                        "done_reason": r.done_reason,
                        "antwort_tokens": r.eval_count,
                        "antwort_zeichen": len(r.antwort),
                        "prompt_tokens": r.prompt_eval_count,
                        "kontext_zeichen": r.kontext_zeichen,
                        "kontext_hash": r.kontext_hash,
                        "think_tag_gefunden": r.think_tag_gefunden,
                        "num_ctx_ueberschritten": r.num_ctx_ueberschritten,
                        "retrieved_chunk_ids": [c.get("chunk_id") for c in chunks] if chunks else [],
                        "retrieved_scores": [c["score"] for c in chunks] if chunks else [],
                    }, ensure_ascii=False) + "\n")

                if chunks is not None:
                    chunk_log = _chunk_log(chunks)
                    tokens = [c["token_count"] for c in chunk_log]
                    log_f.write(json.dumps({
                        "frage_id": frage_id,
                        "frage": frage,
                        "frage_meta": frage_meta,
                        "bedingung": bedingung,
                        "quelle": quelle_key,
                        "top_k": top_k,
                        # Summe der reinen Chunk-Texte (Zeichen inkl. Leerzeichen)
                        "kontext_zeichen_chunks": sum(c["zeichen"] for c in chunk_log),
                        # Summe der Chunk-Tokens (Tokenizer aus dem Chunking, 3.6.2)
                        "kontext_tokens_chunks": sum(tokens) if None not in tokens else None,
                        # Laenge des Kontextblocks im Prompt (inkl. [1]..[5] und Leerzeilen)
                        "kontext_zeichen_prompt": results[0].kontext_zeichen,
                        "kontext_hash": results[0].kontext_hash,
                        "kontext_identisch": kontext_identisch,
                        "chunks": chunk_log,
                    }, ensure_ascii=False) + "\n")
                    log_f.flush()
                out_f.write("".join(block))
                out_f.flush()
                n_ctx = len(chunks) if chunks else 0
                print(f"    Bedingung {bedingung}: {len(results)} Antworten generiert (Chunks={n_ctx}).")

    dauer = time.time() - t0
    print(f"\n[experiment] Fertig in {dauer:.1f}s. Ergebnisse: {out_path}")
    meta["beendet"] = datetime.now().isoformat(timespec="seconds")
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    _zusammenfassung(out_path, log_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=None, help="Nur die ersten N Fragen verarbeiten.")
    parser.add_argument("--demo", action="store_true", help="2 Platzhalterfragen statt echtem Fragenkatalog nutzen.")
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument("--fortsetzen", action="store_true", help="Nach Abbruch weitermachen (fertige Bloecke behalten).")
    gruppe.add_argument("--neu", action="store_true", help="Vorhandene Ergebnisse verwerfen und neu starten.")
    args = parser.parse_args()
    run(limit=args.limit, demo=args.demo, fortsetzen=args.fortsetzen, neu=args.neu)