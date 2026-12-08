"""Format-Maschinenlesbarkeit fuer Quelle B (Frage und Antwort je Thread).
0 = leer oder nur Bild, 1 = Bild enthalten oder Ersatzzeichen, 2 = sauberer Text.
MODE = "inspect" | "run"; benoetigt beautifulsoup4."""

import os
import json
import csv

from bs4 import BeautifulSoup

try:
    from tqdm import tqdm
    TQDM_VERFUEGBAR = True
except ImportError:
    TQDM_VERFUEGBAR = False

# --- KONFIGURATION - HIER ANPASSEN

MODE = "run"  # "inspect" | "run"

# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_B")

INPUT_JSON = os.path.join(ROHDATEN, "korpus.json")
MISSING_ANSWERS_JSON = os.path.join(ROHDATEN, "missing_answer_ids.json")

OUTPUT_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "format_maschinenlesbarkeit_B.csv")

ID_FELDER = ["id", "question_id", "frage_id"]
# IDs fehlender Antworten (nicht Fragen).
ANTWORT_ID_FELDER = ["answer_id", "antwort_id"]
FRAGE_TEXT_FELDER = ["body", "question_text", "frage_text"]
ANTWORT_TEXT_FELDER = ["answer_body", "antwort_text", "accepted_answer"]

# Unterhalb dieser Textlaenge gilt ein Body mit Bildern als textlos.
MIN_TEXTLAENGE = 15

# --- HILFSFUNKTIONEN


def lade_records():
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        for key in ("items", "results", "data", "posts", "threads"):
            if key in data and isinstance(data[key], list):
                return data[key]
        return [data]
    return data


def lade_missing_answer_ids():
    """Liest missing_answer_ids.json (flache Liste von Antwort-IDs)."""
    if not os.path.exists(MISSING_ANSWERS_JSON):
        return set()
    with open(MISSING_ANSWERS_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    ids = set()
    for eintrag in data:
        if isinstance(eintrag, dict):
            for feld in ANTWORT_ID_FELDER + ID_FELDER:
                if feld in eintrag:
                    ids.add(str(eintrag[feld]))
                    break
        else:
            ids.add(str(eintrag))
    return ids


def _first_present(d, keys):
    for k in keys:
        if k in d and d[k]:
            return d[k]
    return None


def hole_id(record, index):
    for feld in ID_FELDER:
        if feld in record and record[feld]:
            return str(record[feld])
    return str(index)


def hole_answer_id(record):
    for feld in ANTWORT_ID_FELDER:
        if feld in record and record[feld]:
            return str(record[feld])
    return None


def analysiere_html(html_text):
    """Gibt (parst_fehlerfrei, text_laenge, anzahl_bilder, hat_ersatzzeichen) zurueck."""
    if not html_text:
        return True, 0, 0, False
    try:
        soup = BeautifulSoup(html_text, "html.parser")
    except Exception:
        return False, 0, 0, False
    text = soup.get_text(strip=True)
    anzahl_bilder = len(soup.find_all("img"))
    hat_ersatzzeichen = "\ufffd" in html_text
    return True, len(text), anzahl_bilder, hat_ersatzzeichen


def bewerte_eintrag(record, missing_ids, rec_id):
    frage_html = _first_present(record, FRAGE_TEXT_FELDER) or ""
    antwort_html = _first_present(record, ANTWORT_TEXT_FELDER) or ""

    # Massgeblich ist nur, ob im finalen Korpus ein Antwortfeld vorhanden ist.
    antwort_fehlt = not antwort_html.strip()

    parst_f, laenge_f, bilder_f, ersatz_f = analysiere_html(frage_html)
    parst_a, laenge_a, bilder_a, ersatz_a = analysiere_html(antwort_html)

    text_laenge = laenge_f + laenge_a
    anzahl_bilder = bilder_f + bilder_a
    hat_ersatzzeichen = ersatz_f or ersatz_a
    parst_fehlerfrei = parst_f and parst_a

    # --- Score 0 Faelle ---
    if not frage_html.strip() and not antwort_html.strip():
        return 0, "Frage und Antwort leer/fehlend.", "leer"
    if antwort_fehlt and text_laenge == 0:
        return 0, "Antwort fehlt und Frage liefert keinen Text.", "antwort_fehlt_leer"
    if not parst_fehlerfrei:
        return 0, "HTML konnte nicht fehlerfrei geparst werden.", "parse_fehler"
    if text_laenge == 0 and anzahl_bilder > 0:
        return 0, f"Inhalt besteht ausschliesslich aus {anzahl_bilder} Bild(ern), kein Text.", "nur_bild"

    # --- Score 1 Faelle ---
    if antwort_fehlt:
        return 1, "Antwort fehlt im finalen Korpus, nur Frage vorhanden/auswertbar.", "antwort_fehlt_mit_frage"
    if anzahl_bilder > 0:
        # Eingebettete Bilder sind ohne OCR nicht maschinenlesbar.
        return 1, (f"Enthaelt {anzahl_bilder} eingebettete(s) Bild(er) neben "
                   f"{text_laenge} Zeichen Text - Bildanteil erfordert zusaetzliche "
                   f"Verarbeitung (z. B. OCR), daher nicht vollstaendig Score 2."), "bild_vorhanden"
    if hat_ersatzzeichen:
        return 1, "Enthaelt Kodierungs-/Ersatzzeichen (moegliche Encoding-Artefakte).", "ersatzzeichen"

    # --- Score 2 ---
    return 2, f"Sauberer, vollstaendig maschinenlesbarer Text ({text_laenge} Zeichen, {anzahl_bilder} Bild(er)).", "sauber"


# --- MODI


def modus_inspect():
    records = lade_records()
    missing_ids = lade_missing_answer_ids()
    print(f"{len(records)} Eintraege gefunden in:\n  {INPUT_JSON}")
    print(f"{len(missing_ids)} IDs in missing_answer_ids.json gefunden.\n")
    if not records:
        return
    erster = records[0]
    print("Felder im ersten Eintrag:", list(erster.keys()))
    rec_id = hole_id(erster, 0)
    score, begruendung, grund = bewerte_eintrag(erster, missing_ids, rec_id)
    print(f"\nTest-Kodierung des ersten Eintrags (id={rec_id}): score={score} ({grund})")
    print(f"  {begruendung}")
    print("\nWenn ID/Felder falsch erkannt wurden: ID_FELDER / FRAGE_TEXT_FELDER / "
          "ANTWORT_TEXT_FELDER anpassen. Sonst -> MODE = 'run'.")


def modus_run():
    records = lade_records()
    missing_ids = lade_missing_answer_ids()

    iterator = tqdm(records, desc="Analysiere", unit="Eintrag") if TQDM_VERFUEGBAR else records

    verteilung = {0: 0, 1: 0, 2: 0}
    gruende = {}
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "score", "begruendung"])
        for i, record in enumerate(iterator):
            rec_id = hole_id(record, i)
            score, begruendung, grund = bewerte_eintrag(record, missing_ids, rec_id)
            verteilung[score] += 1
            gruende[grund] = gruende.get(grund, 0) + 1
            writer.writerow([rec_id, score, begruendung])

    n = len(records)
    print(f"\nFertig -> {OUTPUT_CSV}")
    print(f"Verteilung ueber {n} Eintraege:")
    for wert in (0, 1, 2):
        anteil = verteilung[wert] / n * 100 if n else 0
        print(f"  Score {wert}: {verteilung[wert]} ({anteil:.1f} %)")
    mittelwert = sum(k * v for k, v in verteilung.items()) / n if n else 0
    print(f"Mittelwert: {mittelwert:.3f}")

    print("\nAufschluesselung nach Grund:")
    for grund, anzahl in sorted(gruende.items(), key=lambda x: -x[1]):
        print(f"  {grund}: {anzahl} ({anzahl / n * 100:.1f} %)")


# --- MAIN

if __name__ == "__main__":
    if MODE == "inspect":
        modus_inspect()
    elif MODE == "run":
        modus_run()
    else:
        print("Unbekannter MODE. Bitte 'inspect' oder 'run' setzen.")