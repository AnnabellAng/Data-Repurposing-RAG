"""Schemabindung fuer Quelle A: Anteil des Textes in tabellen- und listenartigen SGML-Elementen.
Anteil 0 -> 2 (frei), bis 0,5 -> 1 (teilstrukturiert), ueber 0,5 -> 0 (starr).
Bei Quelle B ist der Wert konstant 1, dafuer gibt es kein Skript."""

import csv
import glob
import html.entities
import os
import re

from lxml import etree

# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_A")

BASISVERZEICHNIS = ROHDATEN
QUELLORDNER = ["quelle_A_docs", "quelle_A_docs_func", "quelle_A_docs_ref"]
AUSGABE_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "schemabindung_A.csv")


# Strukturelle Container; verschachtelte Elemente werden nicht doppelt gezaehlt.
STRUKTUR_TAGS = {
    "table", "informaltable", "variablelist", "glosslist",
    "segmentedlist", "simplelist",
}

# --- Entity-Aufloesung (wie in accessibility_readability_a.py)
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
    """Strikter Parse-Versuch, mit Fallback auf Fehlerkorrektur (recover=True).
    Gibt das Wurzelelement zurueck (oder None, wenn beides scheitert)."""
    try:
        return etree.fromstring(daten, parser(recover=False))
    except etree.XMLSyntaxError:
        pass
    try:
        return etree.fromstring(daten, parser(recover=True))
    except Exception:
        return None


def normalisierte_textlaenge(element):
    """Textlaenge ohne Markup, Leerraum zu einem Leerzeichen zusammengefasst."""
    return len(" ".join("".join(element.itertext()).split()))


def struktur_text_laenge(element):
    """Textlaenge in strukturellen Containern (ohne Doppelzaehlung)."""
    if not isinstance(element.tag, str):
        return 0
    if etree.QName(element).localname in STRUKTUR_TAGS:
        return normalisierte_textlaenge(element)
    return sum(struktur_text_laenge(kind) for kind in element)


def analysiere_datei(pfad):
    """Rueckgabe: dict mit gesamt_laenge, struktur_laenge, anteil, score, grund."""
    with open(pfad, "r", encoding="utf-8", errors="replace") as f:
        roh_text = f.read()
    daten = loese_zeichen_entities_auf(roh_text).encode("utf-8")
    wurzel = parse_versuch(daten)

    if wurzel is None:
        return {
            "gesamt_laenge": 0, "struktur_laenge": 0, "anteil": "",
            "score": "", "grund": "nicht_parsebar",
        }

    gesamt_laenge = normalisierte_textlaenge(wurzel)
    if gesamt_laenge == 0:
        return {
            "gesamt_laenge": 0, "struktur_laenge": 0, "anteil": "",
            "score": "", "grund": "leer",
        }

    struktur_laenge = struktur_text_laenge(wurzel)
    anteil = struktur_laenge / gesamt_laenge

    if anteil == 0:
        score, grund = 2, "frei_formuliert"
    elif anteil <= 0.5:
        score, grund = 1, "teilstrukturiert"
    else:
        score, grund = 0, "starr_strukturiert"

    return {
        "gesamt_laenge": gesamt_laenge,
        "struktur_laenge": struktur_laenge,
        "anteil": round(anteil, 4),
        "score": score,
        "grund": grund,
    }


def main():
    zeilen = []
    for ordner in QUELLORDNER:
        pfad_muster = os.path.join(BASISVERZEICHNIS, ordner, "*.sgml")
        for datei in sorted(glob.glob(pfad_muster)):
            dateiname = os.path.basename(datei)
            ergebnis = analysiere_datei(datei)
            zeilen.append({
                "quellordner": ordner,
                "dateiname": dateiname,
                "relativer_pfad": f"{ordner}/{dateiname}",
                **ergebnis,
            })

    with open(AUSGABE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "quellordner", "dateiname", "relativer_pfad", "score", "grund",
            "anteil", "gesamt_laenge", "struktur_laenge",
        ])
        writer.writeheader()
        writer.writerows(zeilen)

    auswertbar = [z for z in zeilen if z["score"] != ""]
    nicht_auswertbar = [z for z in zeilen if z["score"] == ""]

    gesamt = len(zeilen)
    print(f"Geprueft: {gesamt} Dateien -> {AUSGABE_CSV}")
    if nicht_auswertbar:
        print(f"Davon nicht auswertbar (leer/nicht parsebar): {len(nicht_auswertbar)} "
              f"-> {[z['relativer_pfad'] for z in nicht_auswertbar]}")

    n = len(auswertbar)
    mittelwert = sum(z["score"] for z in auswertbar) / n if n else 0
    print(f"Mittelwert Schemabindung (nur auswertbare Dateien, n={n}): {mittelwert:.2f}\n")

    print(f"{'Quellordner':<22}{'n':>5}{'Score 2':>9}{'Score 1':>9}{'Score 0':>9}{'Mittel':>9}")
    for ordner in QUELLORDNER:
        teil = [z for z in auswertbar if z["quellordner"] == ordner]
        n_teil = len(teil)
        s2 = sum(1 for z in teil if z["score"] == 2)
        s1 = sum(1 for z in teil if z["score"] == 1)
        s0 = sum(1 for z in teil if z["score"] == 0)
        m = sum(z["score"] for z in teil) / n_teil if n_teil else 0
        print(f"{ordner:<22}{n_teil:>5}{s2:>9}{s1:>9}{s0:>9}{m:>9.2f}")

    gruende = {}
    for z in zeilen:
        gruende[z["grund"]] = gruende.get(z["grund"], 0) + 1
    print("\nAufschluesselung nach Grund:")
    for grund, anzahl in sorted(gruende.items(), key=lambda x: -x[1]):
        print(f"  {grund}: {anzahl} ({anzahl / gesamt * 100:.1f} %)")


if __name__ == "__main__":
    main()