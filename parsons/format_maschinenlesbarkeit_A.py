"""Format-Maschinenlesbarkeit fuer Quelle A ueber einen XML-Parse-Versuch je SGML-Datei.
Generische Zeichen-Entities werden vorher aufgeloest, Datei-Inklusions-Entities nicht.
0 = nicht parsbar oder leer, 1 = nur mit Fehlerkorrektur parsbar oder Bild enthalten, 2 = sauber."""

import csv
import glob
import html.entities
import os
import re

from lxml import etree

# DocBook/SGML-Bildelemente, die ohne zusaetzliche Verarbeitung (OCR o. Ae.)
# nicht maschinenlesbar sind - analog zu <img> bei B.
BILD_TAGS = {"mediaobject", "imagedata", "graphic", "inlinegraphic", "screenshot"}


# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_A")

BASISVERZEICHNIS = ROHDATEN
QUELLORDNER = ["quelle_A_docs", "quelle_A_docs_func", "quelle_A_docs_ref"]
AUSGABE_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "format_maschinenlesbarkeit_A.csv")
# Zeichen-Entities (HTML5-Tabelle plus Ergaenzungen), die vor dem Parsen aufgeloest werden.
_XML_PREDEFINIERT = {"amp", "lt", "gt", "quot", "apos"}
ZEICHEN_ENTITIES = {
    name.rstrip(";"): zeichen
    for name, zeichen in html.entities.html5.items()
    if name.rstrip(";") not in _XML_PREDEFINIERT
}
ZEICHEN_ENTITIES.update(
    {
        "zwsp": "​",  # zero-width space (PostgreSQL-eigene Entity)
        "version": "N",  # Platzhalter fuer die per Build-System eingesetzte Versionsnummer
    }
)

_ENTITY_MUSTER = re.compile(r"&([A-Za-z][A-Za-z0-9]*);")


def loese_zeichen_entities_auf(text):
    def ersetze(match):
        name = match.group(1)
        return ZEICHEN_ENTITIES.get(name, match.group(0))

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
    """Strikter Parse-Versuch, bei Fehler mit Fehlerkorrektur (recover=True)."""
    p_strikt = parser(recover=False)
    try:
        wurzel = etree.fromstring(daten, p_strikt)
        return wurzel, "strikt (artefaktfrei, nach Zeichen-Entity-Aufloesung)", 0, ""
    except etree.XMLSyntaxError as e:
        erste_fehlermeldung = str(e)

    p_recover = parser(recover=True)
    try:
        wurzel = etree.fromstring(daten, p_recover)
        anzahl_fehler = len(p_recover.error_log)
        if wurzel is not None:
            return wurzel, "mit Fehlerkorrektur (recover=True)", anzahl_fehler, erste_fehlermeldung
        return None, "kein Wurzelelement auch mit recover=True", anzahl_fehler, erste_fehlermeldung
    except Exception as e:
        return None, "Parse fehlgeschlagen (auch mit recover=True)", 1, str(e)


def analysiere_inhalt(wurzel):
    """Textlaenge und Bildanzahl aus dem geparsten Baum."""
    if wurzel is None:
        return 0, 0
    # Leerraum normalisieren, damit text_laenge wie bei Quelle B gemessen wird.
    text = " ".join("".join(wurzel.itertext()).split())
    anzahl_bilder = sum(
        1
        for el in wurzel.iter()
        if isinstance(el.tag, str) and etree.QName(el).localname in BILD_TAGS
    )
    return len(text), anzahl_bilder


def bewerte_datei(pfad):
    """Score 0/1/2 aus Parse-Versuch und Inhalt."""
    with open(pfad, "r", encoding="utf-8", errors="replace") as f:
        roh_text = f.read()
    hat_ersatzzeichen = "�" in roh_text
    bereinigter_text = loese_zeichen_entities_auf(roh_text)
    daten = bereinigter_text.encode("utf-8")

    wurzel, methode, anzahl_fehler, erste_fehlermeldung = parse_versuch(daten)
    text_laenge, anzahl_bilder = analysiere_inhalt(wurzel)

    basis = {
        "methode": methode,
        "text_laenge": text_laenge,
        "anzahl_bilder": anzahl_bilder,
        "hat_ersatzzeichen": hat_ersatzzeichen,
        "anzahl_fehler": anzahl_fehler,
        "erste_fehlermeldung": erste_fehlermeldung,
    }

    # --- Score 0 ---
    if wurzel is None:
        return {**basis, "score": 0, "grund": "parse_fehler"}
    if text_laenge == 0 and anzahl_bilder > 0:
        return {**basis, "score": 0, "grund": "nur_bild"}
    if text_laenge == 0:
        return {**basis, "score": 0, "grund": "leer"}

    # --- Score 1 ---
    if "recover" in methode:
        return {**basis, "score": 1, "grund": "strukturell_unvollstaendig"}
    if anzahl_bilder > 0:
        return {**basis, "score": 1, "grund": "bild_vorhanden"}
    if hat_ersatzzeichen:
        return {**basis, "score": 1, "grund": "ersatzzeichen"}

    # --- Score 2 ---
    return {**basis, "score": 2, "grund": "sauber"}


def main():
    zeilen = []
    for ordner in QUELLORDNER:
        pfad_muster = os.path.join(BASISVERZEICHNIS, ordner, "*.sgml")
        for datei in sorted(glob.glob(pfad_muster)):
            dateiname = os.path.basename(datei)
            ergebnis = bewerte_datei(datei)
            zeilen.append(
                {
                    "quellordner": ordner,
                    "dateiname": dateiname,
                    "relativer_pfad": f"{ordner}/{dateiname}",
                    **ergebnis,
                }
            )

    with open(AUSGABE_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "quellordner",
                "dateiname",
                "relativer_pfad",
                "score",
                "grund",
                "methode",
                "text_laenge",
                "anzahl_bilder",
                "hat_ersatzzeichen",
                "anzahl_fehler",
                "erste_fehlermeldung",
            ],
        )
        writer.writeheader()
        writer.writerows(zeilen)

    # --- Zusammenfassung ---
    gesamt = len(zeilen)
    mittelwert = sum(z["score"] for z in zeilen) / gesamt if gesamt else 0
    print(f"Geprueft: {gesamt} Dateien -> {AUSGABE_CSV}")
    print(f"Mittelwert Format-Maschinenlesbarkeit: {mittelwert:.2f}\n")

    print(f"{'Quellordner':<22}{'n':>5}{'Score 2':>9}{'Score 1':>9}{'Score 0':>9}{'Mittel':>9}")
    for ordner in QUELLORDNER:
        teil = [z for z in zeilen if z["quellordner"] == ordner]
        n = len(teil)
        s2 = sum(1 for z in teil if z["score"] == 2)
        s1 = sum(1 for z in teil if z["score"] == 1)
        s0 = sum(1 for z in teil if z["score"] == 0)
        m = sum(z["score"] for z in teil) / n if n else 0
        print(f"{ordner:<22}{n:>5}{s2:>9}{s1:>9}{s0:>9}{m:>9.2f}")

    nullwerte = [z for z in zeilen if z["score"] == 0]
    if nullwerte:
        print(f"\nDateien mit Score 0 (n={len(nullwerte)}):")
        for z in nullwerte:
            print(f"  - {z['relativer_pfad']}: {z['grund']} ({z['methode']})")

    gruende = {}
    for z in zeilen:
        gruende[z["grund"]] = gruende.get(z["grund"], 0) + 1
    print("\nAufschluesselung nach Grund:")
    for grund, anzahl in sorted(gruende.items(), key=lambda x: -x[1]):
        print(f"  {grund}: {anzahl} ({anzahl / gesamt * 100:.1f} %)")


if __name__ == "__main__":
    main()