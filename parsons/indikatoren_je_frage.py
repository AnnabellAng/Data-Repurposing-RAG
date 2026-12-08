"""Parsons-Indikatoren je Frage aus den abgerufenen Segmenten mitteln (Kap. 5.5).

Aufruf: python indikatoren_je_frage.py   (Standardpfade im Repo, sonst: retrieval_log.jsonl indikatoren_A.csv indikatoren_B.csv)
Ausgaben: ergebnisse/indikatoren_je_frage.csv, ergebnisse/indikatoren_gesamt_vs_abgerufen.csv"""
import csv, json, os, sys, statistics as st, collections as C

# --- HIER ANPASSEN, falls deine Dateien andere Namen verwenden
LOG_FRAGE   = "frage_id"     # Feld mit der Frage-ID, z. B. "A_139-Fakt"
LOG_QUELLE  = "bedingung"    # Feld mit der Quelle ("A" / "B"); C-Zeilen werden ignoriert
LOG_CHUNKS  = "chunks"       # Feld mit der Liste der abgerufenen Segmente
CHUNK_DOKID = "parent_id"    # Feld im Segment mit der Dokument-ID, z. B. "A_311" (nicht chunk_id!)
IND_DOKID   = "id"           # Spalte mit der Dokument-ID
# Ausgewertete Indikatoren; fehlt einer in einer Quelle, wird er uebersprungen.
INDIKATOREN = ["format_maschinenlesbarkeit", "granularitaet", "erstellungskontext",
               "kontextabhaengigkeit", "autorenschaft", "schemabindung"]
CSV_TRENNER = None           # None = automatisch erkennen (Komma oder Semikolon)


def fehler(msg):
    sys.exit(f"\nFEHLER: {msg}\n")


def lies_csv(pfad):
    with open(pfad, encoding="utf-8-sig") as fh:
        probe = fh.read(4096); fh.seek(0)
        trenner = CSV_TRENNER or (";" if probe.count(";") > probe.count(",") else ",")
        return list(csv.DictReader(fh, delimiter=trenner))


def zahl(x):
    if x is None or str(x).strip() in ("", "NA", "nan", "None"): return None
    return float(str(x).replace(",", "."))


HIER = os.path.dirname(os.path.abspath(__file__))
ERG = os.path.join(HIER, "ergebnisse")
if len(sys.argv) == 4:
    log_pfad, ind_a, ind_b = sys.argv[1:4]
else:
    log_pfad = os.path.join(HIER, "..", "rag", "daten", "05_experiment", "retrieval_log.jsonl")
    ind_a = ind_b = os.path.join(ERG, "indikatoren_je_dokument.csv")

# ---------- Indikatoren laden
ind = {}
for quelle, pfad in [("A", ind_a), ("B", ind_b)]:
    zeilen = lies_csv(pfad)
    if not zeilen: fehler(f"{pfad} ist leer.")
    if IND_DOKID not in zeilen[0]:
        fehler(f"Spalte '{IND_DOKID}' nicht in {pfad}. Gefundene Spalten: {list(zeilen[0].keys())}\n"
               f"→ oben IND_DOKID anpassen.")
    fehlend = [i for i in INDIKATOREN if i not in zeilen[0]]
    if len(fehlend) == len(INDIKATOREN):
        fehler(f"Keiner der Indikatoren in {pfad}. Gefundene Spalten: {list(zeilen[0].keys())}\n"
               f"→ oben INDIKATOREN anpassen.")
    for z in zeilen:
        q_ = (z.get("quelle") or quelle).strip()  # Spalte "quelle" hat Vorrang (gemeinsame Datei für A und B)
        if q_ != quelle and "quelle" not in z: continue
        if "quelle" in z and q_ != quelle: continue
        ind[z[IND_DOKID].strip()] = {"_quelle": q_, **{i: zahl(z.get(i)) for i in INDIKATOREN}}
    print(f"{pfad}: {len(zeilen)} Dokumente, fehlende Indikatorspalten: {fehlend or 'keine'}")

# ---------- Retrieval-Log laden (Duplikate je Lauf zusammenfassen; Kontext ist laut Hash-Prüfung identisch)
segmente = {}
with open(log_pfad, encoding="utf-8") as fh:
    erste = None
    for nr, zeile in enumerate(fh, 1):
        if not zeile.strip(): continue
        e = json.loads(zeile)
        erste = erste or e
        for feld in (LOG_FRAGE, LOG_QUELLE, LOG_CHUNKS):
            if feld not in e:
                fehler(f"Feld '{feld}' fehlt in Zeile {nr} des Logs. Gefundene Felder: {list(e.keys())}\n"
                       f"→ oben LOG_FRAGE / LOG_QUELLE / LOG_CHUNKS anpassen.")
        q = str(e[LOG_QUELLE]).strip()
        if q not in ("A", "B"): continue
        chunks = e[LOG_CHUNKS]
        if chunks and isinstance(chunks[0], dict) and CHUNK_DOKID not in chunks[0]:
            fehler(f"Feld '{CHUNK_DOKID}' fehlt in den Segmenten. Gefundene Felder im Segment: "
                   f"{list(chunks[0].keys())}\n→ oben CHUNK_DOKID anpassen.")
        doks = [str(c[CHUNK_DOKID] if isinstance(c, dict) else c).strip() for c in chunks]
        schluessel = (e[LOG_FRAGE], q)
        if schluessel in segmente and segmente[schluessel] != doks:
            print(f"WARNUNG: unterschiedlicher Kontext für {schluessel} in verschiedenen Läufen – erster wird verwendet.")
        segmente.setdefault(schluessel, doks)

print(f"Retrieval-Log: {len(segmente)} Frage × Quelle-Kombinationen "
      f"(erwartet 132: {sum(1 for k in segmente if k[1]=='A')} A, {sum(1 for k in segmente if k[1]=='B')} B)")

# ---------- Zuordnung prüfen
nicht_gefunden = sorted({d for doks in segmente.values() for d in doks if d not in ind})
if nicht_gefunden:
    beispiele_log = nicht_gefunden[:5]; beispiele_ind = list(ind.keys())[:5]
    fehler(f"{len(nicht_gefunden)} Dokument-IDs aus dem Log fehlen in den Indikatordateien.\n"
           f"Beispiele aus dem Log: {beispiele_log}\nBeispiele aus den Indikatordateien: {beispiele_ind}\n"
           f"→ IDs haben vermutlich ein anderes Format (z. B. Chunk-ID statt Dokument-ID, Dateiname statt A_2).")

# ---------- Je Frage mitteln
aus = []
for (frage, q), doks in sorted(segmente.items()):
    z = {"frage_id": frage, "quelle": q, "n_segmente": len(doks), "n_dokumente": len(set(doks))}
    for i in INDIKATOREN:
        werte = [ind[d][i] for d in doks if ind[d][i] is not None]
        z[i] = round(st.mean(werte), 4) if werte else ""
    aus.append(z)
with open(os.path.join(ERG, "indikatoren_je_frage.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=aus[0].keys()); w.writeheader(); w.writerows(aus)

# ---------- Gesamt vs. abgerufen (+ Streuung innerhalb der Quelle)
vergl = []
for q in ("A", "B"):
    alle_doks = [d for d, v in ind.items() if v["_quelle"] == q]
    abgerufen = [d for (f, qq), doks in segmente.items() if qq == q for d in doks]
    for i in INDIKATOREN:
        g = [ind[d][i] for d in alle_doks if ind[d][i] is not None]
        a = [ind[d][i] for d in abgerufen if ind[d][i] is not None]
        if not g: continue
        je_frage = [z[i] for z in aus if z["quelle"] == q and z[i] != ""]
        vergl.append({"quelle": q, "indikator": i,
                      "mittel_gesamt": round(st.mean(g), 3), "n_dok_gesamt": len(g),
                      "mittel_abgerufen": round(st.mean(a), 3) if a else "", "n_segmente": len(a),
                      "streut_je_frage": "ja" if len(set(je_frage)) > 1 else "nein"})
with open(os.path.join(ERG, "indikatoren_gesamt_vs_abgerufen.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=vergl[0].keys()); w.writeheader(); w.writerows(vergl)

print("\nGesamt vs. abgerufen:")
for v in vergl:
    print(f"  {v['quelle']}  {v['indikator']:<28} gesamt {v['mittel_gesamt']:>6}  abgerufen {v['mittel_abgerufen']:>6}"
          f"  streut je Frage: {v['streut_je_frage']}")
print("\nGeschrieben: ergebnisse/indikatoren_je_frage.csv, ergebnisse/indikatoren_gesamt_vs_abgerufen.csv")