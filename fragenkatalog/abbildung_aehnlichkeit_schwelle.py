"""Abbildung 3: Verteilung der 1-Nearest-Neighbor Similarity zwischen A und B mit Ausschluss-Schwelle
(unteres Dezil der Best-Matches A->B, wie in themenaehnlichkeit.py).
Aufruf: python abbildung_aehnlichkeit_schwelle.py  -> ergebnisse/abbildung_aehnlichkeit_schwelle.png"""

import os

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ERG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ergebnisse")

a = pd.read_csv(os.path.join(ERG, "schwache_matches_A.csv"))["best_match_similarity"].to_numpy()
b = pd.read_csv(os.path.join(ERG, "schwache_matches_B.csv"))["best_match_similarity"].to_numpy()
schwelle = np.percentile(a, 10)
print(f"A->B: n={len(a)}, M={a.mean():.3f}, Median={np.median(a):.3f}")
print(f"B->A: n={len(b)}, M={b.mean():.3f}, Median={np.median(b):.3f}")
print(f"Schwelle (unteres Dezil A->B): {schwelle:.3f}, ausgeschlossen: {(a <= schwelle).sum()}")

bins = np.linspace(0.3, 0.92, 32)
fig, ax = plt.subplots(figsize=(9, 4.5))
ax.axvspan(bins[0], schwelle, color="#C44E52", alpha=0.08)
ax.hist(a, bins=bins, density=True, alpha=0.6, color="#4C72B0", label=f"Best-Match A→B (n={len(a)})")
ax.hist(b, bins=bins, density=True, alpha=0.6, color="#55A868", label=f"Best-Match B→A (n={len(b)})")
ax.axvline(schwelle, color="#C44E52", linestyle="--", linewidth=1,
           label=f"Ausschluss-Schwelle A→B ({schwelle:.2f})")
ax.set_xlabel("1-Nearest-Neighbor Similarity zum jeweils anderen Korpus")
ax.set_ylabel("Dichte")
ax.set_title("Verteilung der 1-Nearest-Neighbor Similarity\nzwischen Quelle A und Quelle B (Dokument-Ebene)")
ax.legend(fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(ERG, "abbildung_aehnlichkeit_schwelle.png"), dpi=200)
print("Gespeichert: abbildung_aehnlichkeit_schwelle.png")
