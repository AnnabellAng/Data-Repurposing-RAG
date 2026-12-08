"""Kennzahlen zum abgerufenen Kontext (Abschnitt 5.3): Context Recall je Quelle und Fragetyp (Tabelle 5),
Vergleich A/B, Fragen ohne Chunk aus dem Themendokument und Umfang des Kontexts (Tabelle 6).
Aufruf: python kontext_kennzahlen.py  -> ergebnisse/kontext_kennzahlen.json"""

import csv
import json
import os
import statistics as st
from collections import Counter

import numpy as np
from scipy.stats import rankdata, wilcoxon

HIER = os.path.dirname(os.path.abspath(__file__))
CR = os.path.join(HIER, "eingabe", "kontextabdeckung_kodierung.csv")
LOG = os.path.join(HIER, "..", "rag", "daten", "05_experiment", "retrieval_log.jsonl")
AUS = os.path.join(HIER, "ergebnisse", "kontext_kennzahlen.json")

out = {}

# Context Recall (manuelle Kodierung, je Frage und Quelle)
cr = {(r["frage_id"], r["quelle"]): r for r in csv.DictReader(open(CR, encoding="utf-8"))}
fragen = sorted({f for f, _ in cr})
out["context_recall_verteilung"] = {
    q: {t: dict(sorted(Counter(int(r["kontextabdeckung"]) for (f, qq), r in cr.items()
                               if qq == q and r["fragetyp"] == t).items()))
        for t in sorted({r["fragetyp"] for r in cr.values()})}
    for q in ("A", "B")
}

a = np.array([int(cr[(f, "A")]["kontextabdeckung"]) for f in fragen])
b = np.array([int(cr[(f, "B")]["kontextabdeckung"]) for f in fragen])
d = a - b
nz = d[d != 0]
r = rankdata(np.abs(nz))
r_rb = (r[nz > 0].sum() - r[nz < 0].sum()) / r.sum()
# In der Arbeit ohne Stetigkeitskorrektur berichtet (p = 0,077); mit Korrektur wie in hauptauswertung.py p = 0,082
w = wilcoxon(a, b, zero_method="wilcox", correction=False, method="approx")
w_k = wilcoxon(a, b, zero_method="wilcox", correction=True, method="approx")
out["context_recall_A_vs_B"] = {
    "gleich": int((d == 0).sum()), "gleich_beide_2": int(((d == 0) & (a == 2)).sum()),
    "A_hoeher": int((d > 0).sum()), "B_hoeher": int((d < 0).sum()),
    "A2_B0": int(((a == 2) & (b == 0)).sum()), "A0_B2": int(((a == 0) & (b == 2)).sum()),
    "W": float(w.statistic), "p": float(w.pvalue), "p_mit_stetigkeitskorrektur": float(w_k.pvalue),
    "r_rb": float(r_rb),
}

# Abgerufener Kontext (je Frage und Quelle identisch über alle Läufe)
log = {}
for zeile in open(LOG, encoding="utf-8"):
    e = json.loads(zeile)
    log.setdefault((e["frage_id"], e["quelle"]), e)

ohne_themendok = [f for (f, q), e in log.items() if q == "quelle_a"
                  and all(c["parent_id"] != e["frage_meta"]["thema_id"] for c in e["chunks"])]
out["A_ohne_chunk_aus_themendokument"] = {
    "fragen": len(ohne_themendok),
    "davon_context_recall_2": sum(int(cr[(f, "A")]["kontextabdeckung"]) == 2 for f in ohne_themendok),
}

umfang = {}
for q, name in (("quelle_a", "A"), ("quelle_b", "B")):
    es = [e for (f, qq), e in log.items() if qq == q]
    chunks = [c for e in es for c in e["chunks"]]
    umfang[name] = {
        "fragen": len(es),
        "kontext_zeichen_mittel": round(st.mean(e["kontext_zeichen_prompt"] for e in es)),
        "kontext_tokens_mittel": round(st.mean(e["kontext_tokens_chunks"] for e in es)),
        "chunk_tokens_median": st.median(c["token_count"] for c in chunks),
        "erster_treffer_aehnlichkeit_mittel": round(st.mean(e["chunks"][0]["score"] for e in es), 3),
        "abgerufene_chunks": len(chunks),
        "unterschiedliche_dokumente": len({c["parent_id"] for c in chunks}),
    }
out["kontext_umfang"] = umfang

json.dump(out, open(AUS, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
