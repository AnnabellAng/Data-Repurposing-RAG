"""Vorab-Test: veraendert presence_penalty = 1.5 gegenueber 0.0 den SQL-Code in den Antworten?

Aufruf: python vortest_presence_penalty.py --fragen F003,F017 | --demo
Ausgabe: rag/daten/05_experiment/vortest_presence_penalty.md (nicht Teil der Auswertung)"""

from __future__ import annotations

import argparse
import copy
import json

from konfiguration import load_config, resolve_output
from embedding import load_model
from generierung import _check_ollama_reachable, generate_answer, warmup_ollama
from retrieval import RetrievalIndex, embed_query
from experiment import FRAGENKATALOG_PLATZHALTER

PENALTIES = [1.5, 0.0]
RUN_IDXS = [0, 1]  # Seeds 42 und 43: zwei Stichproben je Einstellung


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fragen", type=str, help="Kommagetrennte frage_ids aus dem Fragenkatalog")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    cfg = load_config()
    _check_ollama_reachable(cfg)

    if args.demo:
        fragen = FRAGENKATALOG_PLATZHALTER
    else:
        if not args.fragen:
            parser.error("--fragen oder --demo angeben")
        wanted = [f.strip() for f in args.fragen.split(",")]
        katalog = json.loads((cfg["_data_dir"] / cfg["output"]["fragenkatalog"]).read_text(encoding="utf-8"))
        by_id = {f["frage_id"]: f for f in katalog}
        fehlend = [w for w in wanted if w not in by_id]
        if fehlend:
            raise SystemExit(f"Nicht im Fragenkatalog: {fehlend}")
        fragen = [by_id[w] for w in wanted]

    warmup_ollama(cfg)
    model = load_model()
    indizes = {"A": RetrievalIndex.load(cfg, "quelle_a"), "B": RetrievalIndex.load(cfg, "quelle_b")}
    top_k = cfg["retrieval"]["top_k"]

    out = ["# Presence-Penalty-Test\n",
           f"Modell: {cfg['generation']['ollama_model']}, Werte: {PENALTIES}, Seeds: "
           f"{[cfg['generation']['seed'] + i for i in RUN_IDXS]}\n",
           "Pruefen je Paar: Bezeichner (Tabellen-/Spaltennamen, Funktionen) umbenannt? "
           "SQL verkuerzt, unvollstaendig oder syntaktisch falsch? Inhalt sonst gleichwertig?\n"]

    for item in fragen:
        q_vec = embed_query(model, item["frage"])
        out.append(f"\n---\n\n## {item['frage_id']}: {item['frage']}\n")
        for bed, idx in indizes.items():
            chunks = idx.search(q_vec, k=top_k)
            for run_idx in RUN_IDXS:
                out.append(f"\n### Quelle {bed}, Seed {cfg['generation']['seed'] + run_idx}\n")
                for pp in PENALTIES:
                    c = copy.deepcopy(cfg)
                    c["generation"]["presence_penalty"] = pp
                    r = generate_answer(item["frage"], chunks, c, run_idx)
                    out.append(f"\n**presence_penalty = {pp}** "
                               f"(done_reason={r.done_reason}, tokens={r.eval_count})\n\n{r.antwort}\n")
                print(f"{item['frage_id']} / {bed} / run {run_idx}: fertig")

    path = resolve_output(cfg, "05_experiment/vortest_presence_penalty.md")
    path.write_text("\n".join(out), encoding="utf-8")
    print(f"\nGespeichert: {path}")


if __name__ == "__main__":
    main()