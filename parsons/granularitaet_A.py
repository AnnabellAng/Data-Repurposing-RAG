"""Granularitaet fuer Quelle A (je SGML-Datei, Gliederung ueber sect/refsect).
2 = hoechstens LAENGE_GRENZE Zeichen, 1 = laenger und mindestens 2 Gliederungseinheiten, 0 = laenger ohne Gliederung.
MODE = "inspect" | "run"."""

import csv
import glob
import html.entities
import os
import re

from lxml import etree

# --- KONFIGURATION - HIER ANPASSEN

MODE = "run"  # "inspect" | "run"
# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_A")

BASISVERZEICHNIS = ROHDATEN
QUELLORDNER = ["quelle_A_docs", "quelle_A_docs_func", "quelle_A_docs_ref"]
AUSGABE_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "granularitaet_A.csv")

# Ueberschriften-Elemente, die als "innere Gliederungseinheit" zaehlen.
GLIEDERUNGS_TAGS = {"sect1", "sect2", "sect3", "sect4", "refsect1", "refsect2", "refsect3"}

# Gerundeter Median der Textlaenge von Quelle A (4.934 Zeichen), gilt fuer beide Quellen.
LAENGE_GRENZE = 5000
# Ab dieser Anzahl Ueberschriften gilt ein langer Text als "in Abschnitte gegliedert".
GLIEDERUNG_MIN = 2

# --- ENTITY-AUFLOESUNG / PARSING (identisch zu den anderen Quelle-A-Skripten)

_XML_PREDEFINIERT = {"amp", "lt", "gt", "quot", "apos"}
ZEICHEN_ENTITIES = {
    name.rstrip(";"): zeichen
    for name, zeichen in html.entities.html5.items()
    if name.rstrip(";") not in _XML_PREDEFINIERT
}
ZEICHEN_ENTITIES.update({"zwsp": "​", "version": "N"})

_ENTITY_MUSTER = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")


def loese_zeichen_entities_auf(text):
    def ersetze(match):
        return ZEICHEN_ENTITIES.get(match.group(1), match.group(0))

    return _ENTITY_MUSTER.sub(ersetze, text)


def parser(recover):
    return etree.XMLParser(
        recover=recover,
        resolve_entities=False,
        no_network=True,
        load_dtd=False,
        dtd_validation=False,
    )


def parse_versuch(daten):
    try:
        return etree.fromstring(daten, parser(recover=False))
    except etree.XMLSyntaxError:
        pass
    try:
        return etree.fromstring(daten, parser(recover=True))
    except Exception:
        return None


def sammle_dateien():
    eintraege = []
    for ordner in QUELLORDNER:
        pfad_muster = os.path.join(BASISVERZEICHNIS, ordner, "*.sgml")
        for datei in sorted(glob.glob(pfad_muster)):
            eintraege.append((ordner, os.path.basename(datei), datei))
    return eintraege


def analysiere_datei(pfad):
    """Rueckgabe: dict mit laenge, anzahl_gliederung (oder None, falls leer/nicht
    parsebar)."""
    with open(pfad, "r", encoding="utf-8", errors="replace") as f:
        roh_text = f.read()
    daten = loese_zeichen_entities_auf(roh_text).encode("utf-8")
    wurzel = parse_versuch(daten)
    if wurzel is None:
        return None

    # Leerraum normalisieren, damit die Laenge wie bei Quelle B gemessen wird.
    text = " ".join("".join(wurzel.itertext()).split())
    if not text:
        return None

    anzahl_gliederung = sum(
        1 for el in wurzel.iter()
        if isinstance(el.tag, str) and etree.QName(el).localname in GLIEDERUNGS_TAGS
    )
    return {"laenge": len(text), "anzahl_gliederung": anzahl_gliederung}


def bewerte(laenge, anzahl_gliederung):
    if laenge <= LAENGE_GRENZE:
        return (2, "fein_granular",
                f"Kurze, abgeschlossene Einheit: {laenge} Zeichen, "
                f"{anzahl_gliederung} Ueberschriften.")
    if anzahl_gliederung >= GLIEDERUNG_MIN:
        return (1, "grobe_abschnitte",
                f"Langer, gegliederter Text: {laenge} Zeichen, "
                f"{anzahl_gliederung} Ueberschriften.")
    return (0, "monolithisch",
            f"Langer Block ohne Gliederung: {laenge} Zeichen, "
            f"{anzahl_gliederung} Ueberschriften.")


# --- MODI


def modus_inspect():
    eintraege = sammle_dateien()
    print(f"{len(eintraege)} Dateien in den 3 Quellordnern gefunden.\n")

    laengen, gliederungen = [], []
    nicht_auswertbar = []
    for ordner, dateiname, pfad in eintraege:
        ergebnis = analysiere_datei(pfad)
        if ergebnis is None:
            nicht_auswertbar.append(f"{ordner}/{dateiname}")
            continue
        laengen.append(ergebnis["laenge"])
        gliederungen.append(ergebnis["anzahl_gliederung"])

    if nicht_auswertbar:
        print(f"{len(nicht_auswertbar)} Dateien nicht auswertbar (leer/nicht parsebar): "
              f"{nicht_auswertbar}\n")

    laengen.sort()
    gliederungen.sort()
    n = len(laengen)
    if n:
        def pct(a, p):
            return a[min(int(len(a) * p), len(a) - 1)]

        print(f"Verteilung ueber {n} auswertbare Dateien:")
        for p in (0.1, 0.25, 0.5, 0.75, 0.9, 0.95, 0.99):
            print(f"  p{int(p*100):>2}: Laenge={pct(laengen, p):>7}  "
                  f"Ueberschriften={pct(gliederungen, p):>4}")
        print(f"  max: Laenge={laengen[-1]}  Ueberschriften={gliederungen[-1]}")
        print(f"\nAktuelle Schwellen: LAENGE_GRENZE={LAENGE_GRENZE}, "
              f"GLIEDERUNG_MIN={GLIEDERUNG_MIN}")

        verteilung = {0: 0, 1: 0, 2: 0}
        for l, g in zip(laengen, gliederungen):
            score, _, _ = bewerte(l, g)
            verteilung[score] += 1
        print("\nResultierende Verteilung mit diesen Schwellen:")
        for wert in (0, 1, 2):
            print(f"  Score {wert}: {verteilung[wert]} ({verteilung[wert] / n * 100:.1f} %)")

    print("\nWenn die Verteilung plausibel ist: MODE = 'run' setzen.")


def modus_run():
    eintraege = sammle_dateien()
    zeilen = []
    for ordner, dateiname, pfad in eintraege:
        ergebnis = analysiere_datei(pfad)
        relativer_pfad = f"{ordner}/{dateiname}"
        if ergebnis is None:
            zeilen.append({
                "quellordner": ordner, "dateiname": dateiname, "relativer_pfad": relativer_pfad,
                "score": "", "grund": "nicht_auswertbar", "begruendung": "Leer oder nicht parsebar.",
                "laenge": "", "anzahl_gliederung": "",
            })
            continue
        score, grund, begruendung = bewerte(ergebnis["laenge"], ergebnis["anzahl_gliederung"])
        zeilen.append({
            "quellordner": ordner, "dateiname": dateiname, "relativer_pfad": relativer_pfad,
            "score": score, "grund": grund, "begruendung": begruendung,
            "laenge": ergebnis["laenge"], "anzahl_gliederung": ergebnis["anzahl_gliederung"],
        })

    with open(AUSGABE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "quellordner", "dateiname", "relativer_pfad", "score", "grund", "begruendung",
            "laenge", "anzahl_gliederung",
        ])
        writer.writeheader()
        writer.writerows(zeilen)

    auswertbar = [z for z in zeilen if z["score"] != ""]
    n = len(auswertbar)
    gesamt = len(zeilen)
    print(f"Geprueft: {gesamt} Dateien -> {AUSGABE_CSV}")
    nicht_auswertbar = gesamt - n
    if nicht_auswertbar:
        print(f"Davon nicht auswertbar: {nicht_auswertbar}")

    mittelwert = sum(z["score"] for z in auswertbar) / n if n else 0
    print(f"Mittelwert Granularitaet (n={n}): {mittelwert:.2f}\n")

    print(f"{'Quellordner':<22}{'n':>5}{'Score 2':>9}{'Score 1':>9}{'Score 0':>9}{'Mittel':>9}")
    for ordner in QUELLORDNER:
        teil = [z for z in auswertbar if z["quellordner"] == ordner]
        n_teil = len(teil)
        s2 = sum(1 for z in teil if z["score"] == 2)
        s1 = sum(1 for z in teil if z["score"] == 1)
        s0 = sum(1 for z in teil if z["score"] == 0)
        m = sum(z["score"] for z in teil) / n_teil if n_teil else 0
        print(f"{ordner:<22}{n_teil:>5}{s2:>9}{s1:>9}{s0:>9}{m:>9.2f}")


# --- MAIN

if __name__ == "__main__":
    if MODE == "inspect":
        modus_inspect()
    elif MODE == "run":
        modus_run()
    else:
        print("Unbekannter MODE. Bitte 'inspect' oder 'run' setzen.")