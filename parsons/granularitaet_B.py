"""Granularitaet fuer Quelle B (Frage und Antwort je Thread).
2 = hoechstens LAENGE_GRENZE Zeichen, 1 = laenger und mindestens 2 Gliederungseinheiten, 0 = laenger ohne Gliederung.
MODE = "inspect" | "run"."""

import os
import re
import json
import csv
from bs4 import BeautifulSoup

try:
    from bs4 import XMLParsedAsHTMLWarning, MarkupResemblesLocatorWarning
    import warnings
    warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)
    # bs4 warnt bei Texten, die nur aus einer URL bestehen; hier harmlos.
    warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)
except ImportError:
    pass

try:
    from tqdm import tqdm
    TQDM_VERFUEGBAR = True
except ImportError:
    TQDM_VERFUEGBAR = False

# Anzahl der Regex-Fallbacks, wird am Ende von modus_run() ausgegeben.
_FALLBACK_ZAEHLER = {"anzahl": 0}

# --- KONFIGURATION - HIER ANPASSEN

MODE = "run"  # "inspect" | "run"

# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_B")

INPUT_JSON = os.path.join(ROHDATEN, "korpus.json")
OUTPUT_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "granularitaet_B.csv")

ID_FELDER = ["id", "question_id"]
FRAGE_TEXT_FELDER = ["body", "question_text"]
ANTWORT_TEXT_FELDER = ["answer_body", "antwort_text"]

# Gerundeter Median der Textlaenge von Quelle A (4.934 Zeichen), gilt fuer beide Quellen.
LAENGE_GRENZE = 5000

# Edit/Update-Marker werden nur informativ erfasst (fliessen nicht in den Score ein).
EDIT_MARKER_MUSTER = re.compile(
    r"\b(edit|update)\b\s*[\d#]{0,4}\s*[:\-]", re.IGNORECASE
)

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


def hole_id(record, index):
    for feld in ID_FELDER:
        if feld in record and record[feld]:
            return str(record[feld])
    return str(index)


def _first_present(d, keys):
    for k in keys:
        if k in d and d[k]:
            return d[k]
    return None


def parse_html_robust(html):
    """Parst HTML mit lxml, sonst html.parser, zuletzt per Regex."""
    for parser_name in ("lxml", "html.parser"):
        try:
            return BeautifulSoup(html, parser_name)
        except Exception:
            continue
    return None


def _tags_grob_entfernen(html):
    """Letzter Fallback: Tags per Regex entfernen."""
    text = re.sub(r"<[^>]+>", " ", html)
    return re.sub(r"\s+", " ", text).strip()


def analysiere_text(html):
    if not html:
        return "", 0
    soup = parse_html_robust(html)
    if soup is None:
        _FALLBACK_ZAEHLER["anzahl"] += 1
        text = _tags_grob_entfernen(html)
    else:
        text = soup.get_text(" ", strip=True)
    anzahl_marker = len(EDIT_MARKER_MUSTER.findall(text))
    return text, anzahl_marker


def bewerte_eintrag(record):
    frage_html = _first_present(record, FRAGE_TEXT_FELDER) or ""
    antwort_html = _first_present(record, ANTWORT_TEXT_FELDER) or ""

    frage_text, marker_f = analysiere_text(frage_html)
    antwort_text, marker_a = analysiere_text(antwort_html)

    text_laenge = len(frage_text) + len(antwort_text)
    anzahl_marker = marker_f + marker_a
    # Gliederungseinheiten bei B: Frage und Antwort (jeweils nur, wenn Text vorhanden)
    anzahl_gliederung = int(bool(frage_text)) + int(bool(antwort_text))

    if text_laenge <= LAENGE_GRENZE:
        score, grund = 2, "fein_granular"
        begruendung = f"Kurze, abgeschlossene Einheit: {text_laenge} Zeichen."
    elif anzahl_gliederung >= 2:
        score, grund = 1, "grobe_abschnitte"
        begruendung = (f"Langer, gegliederter Thread: {text_laenge} Zeichen, "
                       f"{anzahl_gliederung} Gliederungseinheiten.")
    else:
        score, grund = 0, "monolithisch"
        begruendung = (f"Langer Block ohne Gliederung: {text_laenge} Zeichen, "
                       f"{anzahl_gliederung} Gliederungseinheit(en).")

    details = {"laenge": text_laenge, "anzahl_gliederung": anzahl_gliederung,
               "edit_marker": anzahl_marker}
    return score, begruendung, grund, details


# --- MODI


def modus_inspect():
    records = lade_records()
    print(f"{len(records)} Eintraege gefunden in:\n  {INPUT_JSON}\n")
    if not records:
        return
    print("Felder im ersten Eintrag:", list(records[0].keys()))

    laengen = []
    for r in records[:200]:
        frage_html = _first_present(r, FRAGE_TEXT_FELDER) or ""
        antwort_html = _first_present(r, ANTWORT_TEXT_FELDER) or ""
        frage_text, _ = analysiere_text(frage_html)
        antwort_text, _ = analysiere_text(antwort_html)
        laengen.append(len(frage_text) + len(antwort_text))
    laengen.sort()
    n = len(laengen)
    if n:
        print(f"\nTextlaengen-Verteilung ueber die ersten {n} Eintraege:")
        print(f"  Min: {laengen[0]}, Median: {laengen[n // 2]}, "
              f"90. Perzentil: {laengen[int(n * 0.9)]}, Max: {laengen[-1]}")
        ueber = sum(1 for l in laengen if l > LAENGE_GRENZE)
        print(f"  Schwelle LAENGE_GRENZE={LAENGE_GRENZE}: {ueber} von {n} "
              f"Eintraegen liegen darueber.")

    score, begruendung, _, _ = bewerte_eintrag(records[0])
    print(f"\nTest-Kodierung des ersten Eintrags: score={score}")
    print(f"  {begruendung}")
    print("\nWenn Felder falsch erkannt wurden: FRAGE_TEXT_FELDER / "
          "ANTWORT_TEXT_FELDER anpassen. Sonst -> MODE = 'run'.")


def modus_run():
    records = lade_records()
    os.makedirs(os.path.dirname(OUTPUT_CSV) or ".", exist_ok=True)

    iterator = tqdm(records, desc="Analysiere", unit="Eintrag") if TQDM_VERFUEGBAR else records

    verteilung = {0: 0, 1: 0, 2: 0}
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "score", "grund", "begruendung",
                         "laenge", "anzahl_gliederung", "edit_marker"])
        for i, record in enumerate(iterator):
            rec_id = hole_id(record, i)
            score, begruendung, grund, details = bewerte_eintrag(record)
            verteilung[score] += 1
            writer.writerow([rec_id, score, grund, begruendung, details["laenge"],
                             details["anzahl_gliederung"], details["edit_marker"]])

    n = len(records)
    print(f"\nFertig -> {OUTPUT_CSV}")
    print(f"Verteilung ueber {n} Eintraege:")
    for wert in (0, 1, 2):
        anteil = verteilung[wert] / n * 100 if n else 0
        print(f"  Score {wert}: {verteilung[wert]} ({anteil:.1f} %)")
    mittelwert = sum(k * v for k, v in verteilung.items()) / n if n else 0
    print(f"Mittelwert: {mittelwert:.3f}")
    if _FALLBACK_ZAEHLER["anzahl"]:
        print(f"\nHinweis: bei {_FALLBACK_ZAEHLER['anzahl']} Frage-/Antwort-Feldern "
              "konnte das HTML nicht regulaer geparst werden (Regex-Fallback "
              "verwendet, keine Struktur erkannt). Diese Eintraege sollten "
              "stichprobenartig manuell geprueft werden - ggf. hilft "
              "'pip install lxml' fuer einen toleranteren Parser.")


# --- MAIN

if __name__ == "__main__":
    if MODE == "inspect":
        modus_inspect()
    elif MODE == "run":
        modus_run()
    else:
        print("Unbekannter MODE. Bitte 'inspect' oder 'run' setzen.")