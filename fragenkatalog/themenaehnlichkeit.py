"""Themenähnlichkeit Quelle A vs. Quelle B auf Dokumentebene (Mittel der Chunk-Embeddings je parent_id).
Berechnet Cross- vs. Within-Source-Cosine-Similarity, Best-Match-Listen, Themenuebersicht und PCA/UMAP-Plots.
Eingabe: rag/daten/03_embeddings/, Ausgaben: ergebnisse/."""

import csv
import json
import os
import re
import numpy as np
import matplotlib.pyplot as plt
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.metrics.pairwise import cosine_similarity

RNG_SEED = 42
np.random.seed(RNG_SEED)

# --- 0) Konfiguration: Embeddings aus rag/daten/03_embeddings, Ausgaben nach ergebnisse/
HIER = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HIER, "..", "rag", "daten", "03_embeddings")

def p(filename):
    return os.path.join(DATA_DIR, filename)

def out(filename):
    return os.path.join(HIER, "ergebnisse", filename)

# --- 1) Daten laden & auf Dokument-Ebene aggregieren

def load_source(npy_path, meta_path):
    emb = np.load(npy_path)
    with open(meta_path, encoding="utf-8") as f:
        meta = json.load(f)
    assert len(emb) == len(meta), f"{npy_path}: Embeddings/Meta-Länge weicht ab"
    return emb, meta


def clean_title(m):
    """Anzeigetitel, bei generischen Platzhaltern mit Fallback."""
    t = (m.get("titel") or "").strip()
    if t and t != "Description":
        return t
    dn = m.get("dateiname") or m.get("parent_id", "")
    dn = re.sub(r"\.\w+$", "", dn)
    dn = dn.replace("_", " ").replace("-", " ").strip()
    return f"{dn.title()} (Description)" if dn else m.get("parent_id", "")


def is_degenerate(text):
    """Erkennt Chunks, die fast nur aus einem wiederholten Zeichen bestehen."""
    stripped = text.replace(" ", "")
    return len(stripped) > 20 and len(set(stripped)) <= 3


def aggregate_to_documents(emb, meta):
    """Mittelt die Chunk-Embeddings je Dokument (parent_id)."""
    doc_vecs = {}
    doc_titles = {}
    doc_preview = {}
    n_skipped = 0
    for vec, m in zip(emb, meta):
        if is_degenerate(m.get("text", "")):
            n_skipped += 1
            continue
        pid = m["parent_id"]
        doc_vecs.setdefault(pid, []).append(vec)
        if m.get("chunk_index") == 0:
            doc_titles[pid] = clean_title(m)
            doc_preview[pid] = m.get("text", "")[:160].replace("\n", " ")
    for pid in doc_vecs:
        doc_titles.setdefault(pid, pid)
        doc_preview.setdefault(pid, "")

    if n_skipped:
        print(f"  ({n_skipped} degenerierte Chunks vor dem Pooling ausgeschlossen)")

    ids = list(doc_vecs.keys())
    mat = np.stack([np.mean(doc_vecs[i], axis=0) for i in ids])
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    mat = mat / norms
    return ids, mat, doc_titles, doc_preview


print("Lade Embeddings...")
emb_a, meta_a = load_source(p("quelle_a.npy"), p("quelle_a_meta.json"))
emb_b, meta_b = load_source(p("quelle_b.npy"), p("quelle_b_meta.json"))
print(f"Quelle A: {emb_a.shape[0]} Chunks")
print(f"Quelle B: {emb_b.shape[0]} Chunks")

ids_a, doc_a, titles_a, preview_a = aggregate_to_documents(emb_a, meta_a)
ids_b, doc_b, titles_b, preview_b = aggregate_to_documents(emb_b, meta_b)
print(f"Quelle A: {doc_a.shape[0]} Dokumente (nach Aggregation)")
print(f"Quelle B: {doc_b.shape[0]} Dokumente (nach Aggregation)")

# --- 2) Cross- vs. Within-Source Cosine Similarity

def upper_triangle(mat_sim):
    """Paarweise Similarities ohne Diagonale und ohne Duplikate (i<j)."""
    n = mat_sim.shape[0]
    iu = np.triu_indices(n, k=1)
    return mat_sim[iu]


sim_aa = upper_triangle(cosine_similarity(doc_a))
sim_bb = upper_triangle(cosine_similarity(doc_b))
sim_ab = cosine_similarity(doc_a, doc_b).flatten()


def describe(name, arr):
    return {
        "name": name,
        "n_pairs": len(arr),
        "mean": float(np.mean(arr)),
        "median": float(np.median(arr)),
        "std": float(np.std(arr)),
        "q25": float(np.percentile(arr, 25)),
        "q75": float(np.percentile(arr, 75)),
    }


stats_aa = describe("A-A (within A)", sim_aa)
stats_bb = describe("B-B (within B)", sim_bb)
stats_ab = describe("A-B (cross)", sim_ab)

within_pooled = np.concatenate([sim_aa, sim_bb])
mean_within = np.mean(within_pooled)
mean_cross = np.mean(sim_ab)

# Cohen's d: Cross-Similarity vs. gepoolte Within-Similarity
pooled_std = np.sqrt(
    ((len(sim_aa) - 1) * np.var(sim_aa, ddof=1) +
     (len(sim_bb) - 1) * np.var(sim_bb, ddof=1) +
     (len(sim_ab) - 1) * np.var(sim_ab, ddof=1)) /
    (len(sim_aa) + len(sim_bb) + len(sim_ab) - 3)
)
cohens_d = (mean_within - mean_cross) / pooled_std

# Mann-Whitney U nur deskriptiv (Vollerhebung, kein Signifikanztest).
u_stat, u_p = stats.mannwhitneyu(within_pooled, sim_ab, alternative="two-sided")

# Best-Match je Dokument aus A -> beste Entsprechung in B (und umgekehrt)
sim_matrix_ab = cosine_similarity(doc_a, doc_b)
best_match_a_to_b = sim_matrix_ab.max(axis=1)
best_match_b_to_a = sim_matrix_ab.max(axis=0)

print("\n=== Kennzahlen (Dokument-Ebene) ===")
for s in (stats_aa, stats_bb, stats_ab):
    print(f"{s['name']:20s}  n={s['n_pairs']:>8}  mean={s['mean']:.4f}  "
          f"median={s['median']:.4f}  std={s['std']:.4f}")

print(f"\nWithin-Source (gepoolt A+B): mean={mean_within:.4f}")
print(f"Cross-Source (A-B):          mean={mean_cross:.4f}")
print(f"Differenz (within - cross):  {mean_within - mean_cross:.4f}")
print(f"Cohen's d:                   {cohens_d:.3f}")
print(f"Mann-Whitney U:               U={u_stat:.1f}, p={u_p:.2e}")
print(f"\nBest-Match A->B: mean={best_match_a_to_b.mean():.4f}, "
      f"median={np.median(best_match_a_to_b):.4f}, "
      f"min={best_match_a_to_b.min():.4f}")
print(f"Best-Match B->A: mean={best_match_b_to_a.mean():.4f}, "
      f"median={np.median(best_match_b_to_a):.4f}, "
      f"min={best_match_b_to_a.min():.4f}")

# A-Dokumente im unteren Quartil der Best-Match-Werte (moegliche Luecken)
threshold = np.percentile(best_match_a_to_b, 10)
gap_idx = np.where(best_match_a_to_b <= threshold)[0]
print(f"\n{len(gap_idx)} Dokumente aus A mit den schwächsten Best-Matches "
      f"in B (<= {threshold:.3f}), z.B.:")
for i in gap_idx[:10]:
    print(f"  - {titles_a[ids_a[i]]}  (best match sim={best_match_a_to_b[i]:.3f})")

# --- 2b) Best-Match-Listen als CSV (beide Richtungen)

best_a_idx = sim_matrix_ab.argmax(axis=1)
rows_a = sorted(
    (
        (ids_a[i], titles_a[ids_a[i]], float(best_match_a_to_b[i]),
         ids_b[best_a_idx[i]], titles_b[ids_b[best_a_idx[i]]])
        for i in range(len(ids_a))
    ),
    key=lambda r: r[2],
)
with open(out("schwache_matches_A.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["doc_id_A", "titel_A", "best_match_similarity", "best_match_doc_id_B", "best_match_titel_B"])
    w.writerows(rows_a)

best_b_idx = sim_matrix_ab.argmax(axis=0)
rows_b = sorted(
    (
        (ids_b[i], titles_b[ids_b[i]], float(best_match_b_to_a[i]),
         ids_a[best_b_idx[i]], titles_a[ids_a[best_b_idx[i]]])
        for i in range(len(ids_b))
    ),
    key=lambda r: r[2],
)
with open(out("schwache_matches_B.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["doc_id_B", "titel_B", "best_match_similarity", "best_match_doc_id_A", "best_match_titel_A"])
    w.writerows(rows_b)

print(f"\nGespeichert: schwache_matches_A.csv ({len(rows_a)} Zeilen, aufsteigend sortiert)")
print(f"Gespeichert: schwache_matches_B.csv ({len(rows_b)} Zeilen, aufsteigend sortiert)")

# --- 2c) Themenuebersicht fuer den Fragenkatalog

NACHBAR_SCHWELLE = 0.6  # ab welcher Similarity ein B-Dokument als "aehnlich" zaehlt
n_aehnliche_b = (sim_matrix_ab > NACHBAR_SCHWELLE).sum(axis=1)  # pro A-Dokument
n_zugewiesene_b = np.bincount(sim_matrix_ab.argmax(axis=0), minlength=len(ids_a))  # B-Docs, die dieses A als eigenen Best-Match haben

uebersicht = []
for i in range(len(ids_a)):
    j = best_a_idx[i]
    uebersicht.append({
        "doc_id_A": ids_a[i],
        "titel_A": titles_a[ids_a[i]],
        "preview_A": preview_a[ids_a[i]],
        "best_match_similarity": round(float(best_match_a_to_b[i]), 3),
        "im_fragenkatalog_nutzbar": "ja" if best_match_a_to_b[i] > threshold else "nein",
        "anzahl_b_dokumente_aehnlich": int(n_aehnliche_b[i]),
        "anzahl_b_dokumente_zugewiesen": int(n_zugewiesene_b[i]),
        "best_match_doc_id_B": ids_b[j],
        "best_match_titel_B": titles_b[ids_b[j]],
        "best_match_preview_B": preview_b[ids_b[j]],
    })
uebersicht.sort(key=lambda r: -r["best_match_similarity"])

with open(out("themen_uebersicht_A_B.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=uebersicht[0].keys())
    w.writeheader()
    w.writerows(uebersicht)

n_nutzbar = sum(1 for r in uebersicht if r["im_fragenkatalog_nutzbar"] == "ja")
print(f"Gespeichert: themen_uebersicht_A_B.csv "
      f"({len(uebersicht)} Zeilen, {n_nutzbar} nutzbar, "
      f"{len(uebersicht) - n_nutzbar} ausgeschlossen)")

# --- 3) Visualisierung

fig, axes = plt.subplots(1, 2, figsize=(13, 5))

axes[0].hist(sim_aa, bins=40, alpha=0.5, label=f"A-A (within), mean={stats_aa['mean']:.3f}", density=True, color="#4C72B0")
axes[0].hist(sim_bb, bins=40, alpha=0.5, label=f"B-B (within), mean={stats_bb['mean']:.3f}", density=True, color="#55A868")
axes[0].hist(sim_ab, bins=40, alpha=0.5, label=f"A-B (cross), mean={stats_ab['mean']:.3f}", density=True, color="#C44E52")
axes[0].axvline(mean_within, color="black", linestyle="--", linewidth=1)
axes[0].axvline(mean_cross, color="firebrick", linestyle="--", linewidth=1)
axes[0].set_xlabel("Cosine Similarity")
axes[0].set_ylabel("Dichte")
axes[0].set_title("Within- vs. Cross-Source Similarity\n(Dokument-Ebene)")
axes[0].legend(fontsize=8)

axes[1].hist(best_match_a_to_b, bins=30, alpha=0.6, label="Best-Match A→B", color="#4C72B0")
axes[1].hist(best_match_b_to_a, bins=30, alpha=0.6, label="Best-Match B→A", color="#55A868")
axes[1].set_xlabel("Beste Cosine Similarity zum jeweils anderen Korpus")
axes[1].set_ylabel("Anzahl Dokumente")
axes[1].set_title("Nearest-Neighbor Best-Match-Verteilung")
axes[1].legend(fontsize=8)

plt.tight_layout()
plt.savefig(out("aehnlichkeit_verteilung.png"), dpi=150)
print("\nGespeichert: similarity_distributions.png")

# --- 2D-Projektionen: PCA (verlässliche globale Abstände) + UMAP (lokale Struktur)

combined = np.vstack([doc_a, doc_b])
labels = np.array(["A"] * len(doc_a) + ["B"] * len(doc_b))

pca = PCA(n_components=2, random_state=RNG_SEED)
coords_pca = pca.fit_transform(combined)
var_explained = pca.explained_variance_ratio_

fig, axes = plt.subplots(1, 2, figsize=(13, 5.5))

for lab, color in [("A", "#4C72B0"), ("B", "#C44E52")]:
    mask = labels == lab
    axes[0].scatter(coords_pca[mask, 0], coords_pca[mask, 1], s=10, alpha=0.5,
                     label=f"Quelle {lab} (n={mask.sum()})", color=color)
axes[0].set_title(f"PCA-Projektion (Dokument-Ebene)\n"
                   f"erklärte Varianz: {var_explained[0]:.1%} + {var_explained[1]:.1%} = "
                   f"{sum(var_explained):.1%}")
axes[0].set_xlabel("PC1")
axes[0].set_ylabel("PC2")
axes[0].legend()

try:
    import umap
    reducer = umap.UMAP(n_components=2, random_state=RNG_SEED, metric="cosine",
                         n_neighbors=15, min_dist=0.1)
    coords_umap = reducer.fit_transform(combined)
    for lab, color in [("A", "#4C72B0"), ("B", "#C44E52")]:
        mask = labels == lab
        axes[1].scatter(coords_umap[mask, 0], coords_umap[mask, 1], s=10, alpha=0.5,
                         label=f"Quelle {lab} (n={mask.sum()})", color=color)
    axes[1].set_title("UMAP-Projektion (Dokument-Ebene)\n"
                       "nur für lokale Nachbarschaften interpretierbar,\n"
                       "NICHT für globale Cluster-Abstände")
    axes[1].set_xlabel("UMAP-1")
    axes[1].set_ylabel("UMAP-2")
    axes[1].legend()
except ImportError:
    axes[1].text(0.5, 0.5, "umap-learn nicht installiert", ha="center", va="center")

plt.tight_layout()
plt.savefig(out("aehnlichkeit_projektion.png"), dpi=150)
print("Gespeichert: similarity_projection.png")

# --- 4) Zusammenfassung als JSON für den Methodenteil / Anhang

summary = {
    "n_docs_a": int(doc_a.shape[0]),
    "n_docs_b": int(doc_b.shape[0]),
    "n_chunks_a": int(emb_a.shape[0]),
    "n_chunks_b": int(emb_b.shape[0]),
    "within_a": stats_aa,
    "within_b": stats_bb,
    "cross_ab": stats_ab,
    "mean_within_pooled": mean_within,
    "mean_cross": mean_cross,
    "diff_within_minus_cross": mean_within - mean_cross,
    "cohens_d": cohens_d,
    "mannwhitney_u": float(u_stat),
    "mannwhitney_p": float(u_p),
    "best_match_a_to_b_mean": float(best_match_a_to_b.mean()),
    "best_match_b_to_a_mean": float(best_match_b_to_a.mean()),
    "pca_explained_variance": [float(v) for v in var_explained],
}

def to_native(o):
    if isinstance(o, dict):
        return {k: to_native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_native(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    return o

with open(out("aehnlichkeit_zusammenfassung.json"), "w", encoding="utf-8") as f:
    json.dump(to_native(summary), f, indent=2, ensure_ascii=False)
print("Gespeichert: similarity_summary.json")