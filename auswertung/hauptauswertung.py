"""Hauptauswertung der Antwortqualität (Kap. 5.3/5.4) mit manuell korrigierten Enthaltungen.

Aufruf: python hauptauswertung.py [--ohne]   (--ohne: Kontrolllauf ohne Korrektur)
Eingaben: ergebnisse/vor_korrektur/antworten_lang.csv, eingabe/enthaltungen_korrekturen.xlsx
Ausgaben in ergebnisse/: antworten.csv, fragen_aggregat.csv, themen_aggregat.csv, ergebnisse.json"""
import csv, json, os, random, sys, collections as C
import numpy as np
import openpyxl
from scipy.stats import wilcoxon, rankdata, binomtest, spearmanr
from statsmodels.stats.multitest import multipletests

HIER = os.path.dirname(os.path.abspath(__file__))
LANG = os.path.join(HIER, "ergebnisse", "vor_korrektur", "antworten_lang.csv")
KORR = os.path.join(HIER, "eingabe", "enthaltungen_korrekturen.xlsx")
OHNE = "--ohne" in sys.argv
AUS = os.path.join(HIER, "ergebnisse", "kontrolle_ohne_korrektur") if OHNE else os.path.join(HIER, "ergebnisse")
os.makedirs(AUS, exist_ok=True)
random.seed(20261025)  # identisch zu antworten_zusammenfuehren.py -> identische Bootstrap-Ziehungen

# ---------- Rohdaten laden
INT = ["lauf", "korrektheit", "falschaussage", "n_falschaussagen", "enthaltung", "alternative",
       "antwort_tokens", "antwort_zeichen", "kontext_zeichen", "abgeschnitten"]
rows = []
for r in csv.DictReader(open(LANG, encoding="utf-8")):
    for k in INT: r[k] = int(float(r[k]))
    r["kontextabdeckung"] = int(r["kontextabdeckung"]) if r["kontextabdeckung"] not in ("", None) else ""
    rows.append(r)
assert len(rows) == 990, len(rows)
idx = {f"{r['frage_id']}|{r['bedingung']}|{r['lauf']}": r for r in rows}

# ---------- Korrekturen anwenden
ws = openpyxl.load_workbook(KORR, data_only=True)["Korrekturen"]
korr = []
for z in list(ws.iter_rows(values_only=True))[1:]:
    if not z[0]: continue
    rid, judge, manuell, k, f, aussage = z[0], z[6], z[7], int(z[8]), int(z[9]), z[10]
    assert rid in idx, f"ID nicht gefunden: {rid}"
    assert idx[rid]["enthaltung"] == 1, f"{rid} ist im Judge-Output keine Enthaltung"
    korr.append(dict(id=rid, manuell=manuell, k=k, f=f, n=1 if (f and aussage) else 0))
assert len(korr) == 33, len(korr)
if not OHNE:
    for c in korr:
        r = idx[c["id"]]
        r["enthaltung"] = 1 if c["manuell"] == "Enthaltung" else 0
        r["korrektheit"], r["falschaussage"], r["n_falschaussagen"] = c["k"], c["f"], c["n"]
        r["korrigiert"] = 1
for r in rows: r.setdefault("korrigiert", 0)

with open(os.path.join(AUS, "antworten.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)

B = ["A", "B", "C"]
out = {"n_antworten": len(rows), "korrektur_angewendet": not OHNE,
       "korrekturen": {"gesamt": len(korr), "enthaltung_bestaetigt": sum(c["manuell"] == "Enthaltung" for c in korr)}}

# ---------- Deskriptiv je Bedingung
desk = {}
for b in B:
    x = [r for r in rows if r["bedingung"] == b]
    k = C.Counter(r["korrektheit"] for r in x)
    desk[b] = dict(n=len(x), korrektheit_mittel=np.mean([r["korrektheit"] for r in x]),
                   k0=k[0], k1=k[1], k2=k[2], anteil_k2=k[2] / len(x),
                   falschaussage_anteil=np.mean([r["falschaussage"] for r in x]),
                   falschaussage_anzahl=sum(r["falschaussage"] for r in x),
                   falschaussagen_je_antwort=np.mean([r["n_falschaussagen"] for r in x]),
                   falschaussagen_je_100_tokens=100 * sum(r["n_falschaussagen"] for r in x) / sum(r["antwort_tokens"] for r in x),
                   enthaltungen=sum(r["enthaltung"] for r in x), alternativen=sum(r["alternative"] for r in x),
                   antwort_tokens_mittel=np.mean([r["antwort_tokens"] for r in x]),
                   antwort_tokens_median=float(np.median([r["antwort_tokens"] for r in x])),
                   abgeschnitten=sum(r["abgeschnitten"] for r in x))
    g = C.defaultdict(list)
    for r in x: g[r["frage_id"]].append(r)
    desk[b]["stabilitaet_korrektheit"] = np.mean([C.Counter(r["korrektheit"] for r in v).most_common(1)[0][1] / len(v) for v in g.values()])
    desk[b]["stabilitaet_falschaussage"] = np.mean([C.Counter(r["falschaussage"] for r in v).most_common(1)[0][1] / len(v) for v in g.values()])
    desk[b]["fragen_alle_5_gleich_korrektheit"] = sum(len({r["korrektheit"] for r in v}) == 1 for v in g.values())
    desk[b]["nach_fragetyp"] = {t: dict(korrektheit=np.mean([r["korrektheit"] for r in x if r["fragetyp"] == t]),
                                        falschaussage=np.mean([r["falschaussage"] for r in x if r["fragetyp"] == t]),
                                        enthaltungen=sum(r["enthaltung"] for r in x if r["fragetyp"] == t))
                               for t in ["Fakt", "Prozedural", "Troubleshooting"]}
    ne = [r for r in x if not r["enthaltung"]]
    desk[b]["spearman_laenge_falschaussage_ohne_enth"] = float(spearmanr([r["antwort_tokens"] for r in ne], [r["falschaussage"] for r in ne])[0])
out["deskriptiv"] = desk

# Längenquartile: Grenzen über alle Antworten ohne Enthaltung aller Bedingungen
ne_all = [r for r in rows if not r["enthaltung"]]
q = np.quantile([r["antwort_tokens"] for r in ne_all], [.25, .5, .75])
def quart(t): return int(np.searchsorted(q, t, side="right"))  # 0..3
out["laengenquartile"] = {"grenzen_tokens": [float(v) for v in q],
                          **{b: [float(np.mean([r["falschaussage"] for r in ne_all if r["bedingung"] == b and quart(r["antwort_tokens"]) == i]))
                                 if any(r["bedingung"] == b and quart(r["antwort_tokens"]) == i for r in ne_all) else None
                                 for i in range(4)] for b in B}}

# ---------- Aggregation
def agg(level):
    d = C.defaultdict(list)
    for r in rows: d[(r[level], r["bedingung"])].append(r)
    return {k: dict(korrektheit=np.mean([r["korrektheit"] for r in v]), falschaussage=np.mean([r["falschaussage"] for r in v]))
            for k, v in d.items()}
F = agg("frage_id")
fragen = sorted({r["frage_id"] for r in rows})
thema_of = {r["frage_id"]: r["thema"] for r in rows}
themen = sorted({r["thema"] for r in rows})
T = {(t, b): {m: np.mean([F[(f, b)][m] for f in fragen if thema_of[f] == t]) for m in ["korrektheit", "falschaussage"]}
     for t in themen for b in B}
with open(os.path.join(AUS, "fragen_aggregat.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["frage_id", "thema"] + [f"{m}_{b}" for m in ["korrektheit", "falschaussage"] for b in B])
    for f in fragen: w.writerow([f, thema_of[f]] + [round(F[(f, b)][m], 3) for m in ["korrektheit", "falschaussage"] for b in B])
with open(os.path.join(AUS, "themen_aggregat.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.writer(fh); w.writerow(["thema"] + [f"{m}_{b}" for m in ["korrektheit", "falschaussage"] for b in B])
    for t in themen: w.writerow([t] + [round(T[(t, b)][m], 3) for m in ["korrektheit", "falschaussage"] for b in B])


def rbc(d):
    d = np.asarray([v for v in d if abs(v) > 1e-12])
    if not len(d): return 0.0
    r = rankdata(np.abs(d)); return float((r[d > 0].sum() - r[d < 0].sum()) / r.sum())


def boot_ci(units, x, y, n=5000):
    idx_ = list(range(len(units))); vals = []
    for _ in range(n):
        s = [random.choice(idx_) for _ in idx_]
        vals.append(np.mean([x[i] - y[i] for i in s]))
    vals.sort(); return [float(vals[int(.025 * n)]), float(vals[int(.975 * n)])]


def vergleich(b1, b2, level="thema", exclude=()):
    res = {}
    keys = [t for t in themen] if level == "thema" else [f for f in fragen if f not in exclude]
    src = T if level == "thema" else F
    if level == "thema" and exclude:
        src = {}
        for t in themen:
            fs = [f for f in fragen if thema_of[f] == t and f not in exclude]
            for b in B:
                src[(t, b)] = {m: (np.mean([F[(f, b)][m] for f in fs]) if fs else np.nan) for m in ["korrektheit", "falschaussage"]}
        keys = [t for t in themen if not np.isnan(src[(t, b1)]["korrektheit"])]
    for m in ["korrektheit", "falschaussage"]:
        x = [round(float(src[(k, b1)][m]), 10) for k in keys]; y = [round(float(src[(k, b2)][m]), 10) for k in keys]
        d = np.array(x) - np.array(y)
        nz = int(np.sum(np.abs(d) > 1e-12))
        try:
            w = wilcoxon(x, y, zero_method="wilcox", alternative="two-sided", method="approx", correction=True)
            p, W = float(w.pvalue), float(w.statistic)
        except ValueError:
            p, W = 1.0, float("nan")
        pos, neg = int(np.sum(d > 1e-12)), int(np.sum(d < -1e-12))
        sign_p = float(binomtest(pos, pos + neg, 0.5).pvalue) if pos + neg else 1.0
        res[m] = dict(n=len(keys), n_ungleich=nz, nulldifferenzen=len(keys) - nz, mittel_1=float(np.mean(x)), mittel_2=float(np.mean(y)),
                      mittlere_differenz=float(np.mean(d)), boot_ki95=boot_ci(keys, x, y), W=W, p=p, r_rb=rbc(d),
                      positiv=pos, negativ=neg, vorzeichentest_p=sign_p)
    return res


def holm(res_list):
    ps = [r[m]["p"] for r in res_list for m in ["korrektheit", "falschaussage"]]
    adj = multipletests(ps, method="holm")[1]
    i = 0
    for r in res_list:
        for m in ["korrektheit", "falschaussage"]:
            r[m]["p_holm"] = float(adj[i]); i += 1


# Reihenfolge der Aufrufe nicht aendern (bestimmt die Bootstrap-Ziehungen).
ab = vergleich("A", "B"); holm([ab])
ac = vergleich("A", "C"); bc = vergleich("B", "C"); holm([ac, bc])
out["A_vs_B_themen"] = ab
out["A_vs_C_themen"] = ac
out["B_vs_C_themen"] = bc
out["A_vs_B_fragen"] = vergleich("A", "B", level="frage")

vorwissen = sorted(f for f in fragen if sum(r["korrektheit"] == 2 for r in rows if r["frage_id"] == f and r["bedingung"] == "C") >= 4)
out["vorwissen_fragen"] = vorwissen
out["A_vs_B_ohne_vorwissen_themen"] = vergleich("A", "B", level="thema", exclude=set(vorwissen))
out["A_vs_B_ohne_vorwissen_fragen"] = vergleich("A", "B", level="frage", exclude=set(vorwissen))

# ---------- Diagnostik: Kontextabdeckung × Korrektheit
diag = {}
for b in ["A", "B"]:
    ct = C.Counter((r["kontextabdeckung"], r["korrektheit"]) for r in rows if r["bedingung"] == b)
    diag[b] = {f"CR{c}": {f"K{k}": ct[(c, k)] for k in (0, 1, 2)} for c in (0, 1, 2)}
    for c in (0, 1, 2):
        x = [r for r in rows if r["bedingung"] == b and r["kontextabdeckung"] == c]
        diag[b][f"CR{c}"]["n"] = len(x)
        diag[b][f"CR{c}"]["falschaussage_anteil"] = float(np.mean([r["falschaussage"] for r in x])) if x else None
        diag[b][f"CR{c}"]["enthaltungen"] = sum(r["enthaltung"] for r in x)
out["kontextabdeckung_x_korrektheit"] = diag
out["enthaltungen"] = sorted(f"{r['frage_id']}|{r['bedingung']}|{r['lauf']}" for r in rows if r["enthaltung"])


def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.floating, np.integer)): return float(o)
    return o


json.dump(clean(out), open(os.path.join(AUS, "ergebnisse.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(json.dumps(clean(out), indent=1, ensure_ascii=False)[:20000])