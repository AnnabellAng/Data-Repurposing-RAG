"""Spearman-Korrelationen je Quelle zwischen Parsons-Indikatoren (je Frage gemittelt) und Antwortqualität (Kap. 5.5.2, Tabelle 15).

Aufruf: python korrelationen.py   (Standardpfade im Repo, sonst: indikatoren_je_frage.csv fragen_aggregat.csv antworten.csv)
Ausgabe: ergebnisse/korrelationen.csv
"""
import csv, os, sys, collections as C
from scipy.stats import spearmanr

HIER = os.path.dirname(os.path.abspath(__file__))
ERG = os.path.join(HIER, "ergebnisse")
AUSWERTUNG = os.path.join(HIER, "..", "auswertung", "ergebnisse")
if len(sys.argv) == 4:
    p_pfad, f_pfad, a_pfad = sys.argv[1:4]
else:
    p_pfad = os.path.join(ERG, "indikatoren_je_frage.csv")
    f_pfad = os.path.join(AUSWERTUNG, "fragen_aggregat.csv")
    a_pfad = os.path.join(AUSWERTUNG, "antworten.csv")

# Indikatoren, die nur bei weniger Fragen vom häufigsten Wert abweichen, werden nicht ausgewertet
# (betrifft den Erstellungskontext von Quelle A mit zwei abweichenden Fragen).
MIN_ABWEICHEND = 3

P = list(csv.DictReader(open(p_pfad, encoding="utf-8")))
F = {r["frage_id"]: r for r in csv.DictReader(open(f_pfad, encoding="utf-8"))}
CR = {}
for r in csv.DictReader(open(a_pfad, encoding="utf-8")):
    if r["bedingung"] in ("A", "B"):
        CR[(r["frage_id"], r["bedingung"])] = int(r["kontextabdeckung"])

INDIKATOREN = ["format_maschinenlesbarkeit", "granularitaet", "erstellungskontext",
               "kontextabhaengigkeit", "autorenschaft", "schemabindung"]
aus = []
for q in ("A", "B"):
    zeilen = [r for r in P if r["quelle"] == q]
    for i in INDIKATOREN:
        x = [float(r[i]) for r in zeilen if r[i] != ""]
        if len(x) < len(zeilen) or len(set(x)) < 2:
            continue  # Indikator fehlt oder ist konstant
        modal = C.Counter(x).most_common(1)[0][0]
        n_abw = sum(v != modal for v in x)
        if n_abw < MIN_ABWEICHEND:
            print(f"Nicht ausgewertet: {q} {i} (nur {n_abw} Fragen weichen vom häufigsten Wert ab)")
            continue
        for m, name in [("korrektheit", "Korrektheit"), ("falschaussage", "Falschaussage"), ("cr", "Context Recall")]:
            y = [CR[(r["frage_id"], q)] if m == "cr" else float(F[r["frage_id"]][f"{m}_{q}"]) for r in zeilen]
            rho, p = spearmanr(x, y)
            aus.append(dict(quelle=q, indikator=i, metrik=name, rho=round(float(rho), 3), p=round(float(p), 4),
                            n=len(x), fragen_abweichend_vom_modalwert=n_abw))

with open(os.path.join(ERG, "korrelationen.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=aus[0].keys()); w.writeheader(); w.writerows(aus)
for a in aus:
    print(f"{a['quelle']}  {a['indikator']:<28} {a['metrik']:<15} rho {a['rho']:+.3f}  p {a['p']:.3f}  "
          f"(abweichend: {a['fragen_abweichend_vom_modalwert']})")
print(f"{len(aus)} Zusammenhänge, kleinstes p = {min(a['p'] for a in aus):.3f}. Geschrieben: ergebnisse/korrelationen.csv")
