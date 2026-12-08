"""Autorenschaft fuer Quelle B: 1 = Accounts von Frage und Antwort existieren, 0 = mindestens einer geloescht.
MODE = "inspect" | "run"."""

import os
import re
import csv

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

INPUT_CSV = os.path.join(ROHDATEN, "metadaten.csv")

OUTPUT_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "autorenschaft_B.csv")

ID_FELDER = ["question_id"]

# Anzeigename-Felder (aus deinen Metadaten)
FRAGE_AUTOR_FELDER = ["autor_frage"]
ANTWORT_AUTOR_FELDER = ["autor_antwort"]

# Kein Account-ID-Feld vorhanden, Erkennung nur ueber GELOESCHT_MUSTER.
FRAGE_AUTOR_ID_FELDER = []
ANTWORT_AUTOR_ID_FELDER = []

# Typischer SE-Platzhaltername fuer geloeschte Accounts: "user" + Zahl
GELOESCHT_MUSTER = re.compile(r"^user\d+$", re.IGNORECASE)

# --- HILFSFUNKTIONEN


def lade_records():
    with open(INPUT_CSV, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _first_present(d, keys):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None


def hole_id(record, index):
    for feld in ID_FELDER:
        if feld in record and record[feld]:
            return str(record[feld])
    return str(index)


def autor_existiert(record, name_felder, id_felder):
    """Gibt (existiert: bool, begruendungsteil: str) zurueck."""
    autor_id = _first_present(record, id_felder)
    name = _first_present(record, name_felder)

    if autor_id is not None:
        # explizites ID-Feld vorhanden -> massgeblich
        if autor_id in (None, "", 0, "0"):
            return False, f"Autor-ID leer/0 (Name: {name!r})"
        return True, f"Autor-ID vorhanden ({autor_id})"

    if not name:
        return False, "kein Autorenname vorhanden"
    if GELOESCHT_MUSTER.match(str(name).strip()):
        return False, f"Anzeigename '{name}' entspricht Platzhalter fuer geloeschten Account"
    return True, f"Anzeigename '{name}' vorhanden"


def bewerte_eintrag(record):
    frage_ok, frage_grund = autor_existiert(record, FRAGE_AUTOR_FELDER, FRAGE_AUTOR_ID_FELDER)
    antwort_ok, antwort_grund = autor_existiert(record, ANTWORT_AUTOR_FELDER, ANTWORT_AUTOR_ID_FELDER)

    if frage_ok and antwort_ok:
        return 1, f"Beide Accounts vorhanden - Frage: {frage_grund}; Antwort: {antwort_grund}", "beide_vorhanden"
    if not frage_ok and not antwort_ok:
        return 0, f"Beide Accounts geloescht/unbekannt - Frage: {frage_grund}; Antwort: {antwort_grund}", "beide_fehlen"
    fehlender_teil = "Frage" if not frage_ok else "Antwort"
    grund = frage_grund if not frage_ok else antwort_grund
    return 0, f"{fehlender_teil}-Autor geloescht/unbekannt ({grund}).", "einer_fehlt"


# --- MODI


def modus_inspect():
    records = lade_records()
    print(f"{len(records)} Eintraege gefunden in:\n  {INPUT_CSV}\n")
    if not records:
        return
    erster = records[0]
    print("Felder im ersten Eintrag:", list(erster.keys()))
    score, begruendung, grund = bewerte_eintrag(erster)
    print(f"\nTest-Kodierung des ersten Eintrags: score={score} ({grund})")
    print(f"  {begruendung}")
    print("\nWenn Autor-Felder falsch erkannt wurden: FRAGE_AUTOR_FELDER / "
          "ANTWORT_AUTOR_FELDER / *_ID_FELDER anpassen. Sonst -> MODE = 'run'.")


def modus_run():
    records = lade_records()
    os.makedirs(os.path.dirname(OUTPUT_CSV) or ".", exist_ok=True)

    iterator = tqdm(records, desc="Analysiere", unit="Eintrag") if TQDM_VERFUEGBAR else records

    verteilung = {0: 0, 1: 0}
    gruende = {}
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "score", "begruendung"])
        for i, record in enumerate(iterator):
            rec_id = hole_id(record, i)
            score, begruendung, grund = bewerte_eintrag(record)
            verteilung[score] += 1
            gruende[grund] = gruende.get(grund, 0) + 1
            writer.writerow([rec_id, score, begruendung])

    n = len(records)
    print(f"\nFertig -> {OUTPUT_CSV}")
    print(f"Verteilung ueber {n} Eintraege:")
    for wert in (0, 1):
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