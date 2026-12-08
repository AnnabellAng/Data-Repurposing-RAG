"""Ueberfuehrt Quelle A (SGML) und Quelle B (JSON) in ein einheitliches JSON-Schema je Dokument.
Querverweise <xref> in A werden ueber eine ID-zu-Titel-Map in Text aufgeloest."""

import json
import re

import pandas as pd
from bs4 import BeautifulSoup

from konfiguration import load_config, resolve_output

CFG = load_config()
ROHDATEN_DIR = CFG["_rohdaten_dir"]
QUELLE_A_ROOT = ROHDATEN_DIR / CFG["rohdaten"]["quelle_a"]["ordner"]

QUELLE_A_DIRS = {
    name: QUELLE_A_ROOT / name
    for name in CFG["rohdaten"]["quelle_a"]["unterordner"]
}

PFAD_KATEGORISIERUNG = QUELLE_A_ROOT / CFG["rohdaten"]["quelle_a"]["kategorisierung_csv"]
PFAD_GIT_META_DOCS = QUELLE_A_ROOT / CFG["rohdaten"]["quelle_a"]["git_meta_docs_csv"]
PFAD_GIT_META_REF_FUNC = QUELLE_A_ROOT / CFG["rohdaten"]["quelle_a"]["git_meta_ref_func_csv"]

PFAD_QUELLE_B = ROHDATEN_DIR / CFG["rohdaten"]["quelle_b"]["merged_json"]

OUTPUT_A = resolve_output(CFG, CFG["output"]["unified"]["quelle_a"])
OUTPUT_B = resolve_output(CFG, CFG["output"]["unified"]["quelle_b"])

KERNFELDER = set(CFG["schema"]["kernfelder"])


# --- ID-Titel-Map fuer Querverweise (<xref linkend="...">)

_LINKEND_PREFIXE = ("guc-", "sql-", "app-", "func-", "catalog-", "view-", "protocol-")


def leserlich_aus_linkend(linkend: str) -> str:
    """Fallback: lesbarer Text aus dem linkend-Attribut."""
    if not linkend:
        return ""
    rest = linkend
    for prefix in _LINKEND_PREFIXE:
        if rest.startswith(prefix):
            rest = rest[len(prefix):]
            break
    return rest.replace("-", "_")


def extrahiere_titel(element) -> str | None:
    """Titel eines Elements mit id-Attribut."""
    title_tag = element.find("title", recursive=True)
    if title_tag and title_tag.get_text(strip=True):
        return title_tag.get_text(" ", strip=True)

    varname_tag = element.find("varname")
    if varname_tag and varname_tag.get_text(strip=True):
        return varname_tag.get_text(strip=True)

    refname_tag = element.find("refname")
    if refname_tag and refname_tag.get_text(strip=True):
        return refname_tag.get_text(strip=True)

    text = element.get_text(" ", strip=True)
    return text[:60] if text else None


def baue_id_titel_map(dirs: dict) -> dict:
    """Globale ID-zu-Titel-Map aus allen SGML-Dateien."""
    id_map: dict[str, str] = {}
    dateien = []
    for ordner in dirs.values():
        if ordner.exists():
            dateien.extend(sorted(ordner.glob("*.sgml")))

    print(f"Baue ID-Titel-Map aus {len(dateien)} SGML-Dateien ...")
    for pfad in dateien:
        roh = pfad.read_text(encoding="utf-8", errors="ignore")
        soup = BeautifulSoup(roh, "lxml")
        for element in soup.find_all(id=True):
            id_wert = element.get("id")
            if id_wert in id_map:
                continue  # erster Treffer gewinnt, IDs sollten global eindeutig sein
            titel = extrahiere_titel(element)
            if titel:
                id_map[id_wert] = titel

    print(f"ID-Titel-Map fertig: {len(id_map)} IDs mit Titel gefunden.")
    return id_map


# --- Hilfsfunktionen

# globale Zaehler fuer die Aufloesungsstatistik (siehe main())
XREF_STATS = {"gesamt": 0, "aus_map": 0, "aus_heuristik": 0, "leer": 0}


def bereinige_text(roh: str, ist_html_oder_sgml: bool = True, id_map: dict | None = None) -> str:
    if not roh:
        return ""
    if ist_html_oder_sgml:
        soup = BeautifulSoup(roh, "lxml")
        for xref in soup.find_all("xref"):
            linkend = xref.get("linkend", "")
            XREF_STATS["gesamt"] += 1
            ersatz = id_map.get(linkend) if id_map else None
            if ersatz:
                XREF_STATS["aus_map"] += 1
            else:
                ersatz = leserlich_aus_linkend(linkend)
                if ersatz:
                    XREF_STATS["aus_heuristik"] += 1
                else:
                    XREF_STATS["leer"] += 1
            xref.replace_with(ersatz)
        text = soup.get_text(separator=" ")
    else:
        text = roh
    text = re.sub(r"\s+", " ", text).strip()
    return text


def leite_quellordner_aus_pfad_ab(pfad: str) -> str:
    """z.B. 'doc/src/sgml/func/allfiles.sgml' -> 'quelle_A_docs_func'."""
    if "/func/" in pfad:
        return "quelle_A_docs_func"
    if "/ref/" in pfad:
        return "quelle_A_docs_ref"
    return "quelle_A_docs"


# --- Quelle A aufbauen

def baue_quelle_a_dokumente() -> list[dict]:
    id_map = baue_id_titel_map(QUELLE_A_DIRS)

    kategorisierung = pd.read_csv(PFAD_KATEGORISIERUNG, sep=";")

    git_docs = pd.read_csv(PFAD_GIT_META_DOCS)
    git_docs = git_docs.rename(columns={"letzte_commit_hash": "commit_hash"})
    git_docs["quellordner"] = "quelle_A_docs"

    git_ref_func = pd.read_csv(PFAD_GIT_META_REF_FUNC)
    git_ref_func["quellordner"] = git_ref_func["pfad"].apply(leite_quellordner_aus_pfad_ab)

    git_gesamt = pd.concat(
        [
            git_docs[["dateiname", "quellordner", "letzte_aenderung_datum", "letzter_autor", "commit_hash", "quelle_url"]],
            git_ref_func[["dateiname", "quellordner", "letzte_aenderung_datum", "letzter_autor", "commit_hash", "quelle_url"]],
        ],
        ignore_index=True,
    )

    # Nur Kategorisierung + Git-Metadaten zusammenfuehren, keine Parsons-Werte
    df = kategorisierung.merge(git_gesamt, on=["dateiname", "quellordner"], how="left")

    fehlend = df[df["letzte_aenderung_datum"].isna()]
    if len(fehlend):
        print(f"WARNUNG: {len(fehlend)} Dateien ohne Git-Metadaten-Match:")
        print(fehlend[["dateiname", "quellordner"]].to_string(index=False))

    dokumente = []
    for _, zeile in df.iterrows():
        pfad = QUELLE_A_ROOT / zeile["relativer_pfad"]
        if not pfad.exists():
            print(f"WARNUNG: Datei nicht gefunden: {pfad}")
            continue
        roh = pfad.read_text(encoding="utf-8", errors="ignore")
        text = bereinige_text(roh, ist_html_oder_sgml=True, id_map=id_map)

        titel_match = re.search(r"<title>(.*?)</title>", roh, re.IGNORECASE | re.DOTALL)
        titel = bereinige_text(titel_match.group(1), ist_html_oder_sgml=True) if titel_match else zeile["dateiname"]

        dokumente.append({
            "id": f"A_{zeile['lfd_nr']}",
            "quelle": "A",
            "titel": titel,
            "text": text,
            "datum": zeile.get("letzte_aenderung_datum"),
            "autor": zeile.get("letzter_autor"),
            "url": zeile.get("quelle_url"),
            "lizenz": "PostgreSQL-Lizenz",
            "dateiname": zeile["dateiname"],
            "kategorie": zeile["kategorie"],
            "quellordner": zeile["quellordner"],
            "commit_hash": zeile.get("commit_hash"),
        })

    return dokumente


# --- Quelle B aufbauen

def baue_quelle_b_dokumente() -> list[dict]:
    with open(PFAD_QUELLE_B, encoding="utf-8") as f:
        roh_threads = json.load(f)

    dokumente = []
    for eintrag in roh_threads:
        frage_clean = bereinige_text(eintrag.get("body", ""))
        antwort_clean = bereinige_text(eintrag.get("answer_body", ""))
        titel = eintrag.get("title", "")
        gesamttext = f"{titel} {frage_clean} {antwort_clean}".strip()
        gesamttext = re.sub(r"\s+", " ", gesamttext)

        dokumente.append({
            "id": f"B_{eintrag['id']}",
            "quelle": "B",
            "titel": titel,
            "text": gesamttext,
            "datum": eintrag.get("created"),
            "autor": eintrag.get("author"),
            "url": eintrag.get("url"),
            "lizenz": eintrag.get("license"),
            "score": eintrag.get("score"),
            "views": eintrag.get("views"),
            "tags": eintrag.get("tags"),
            "sample_source": eintrag.get("sample_source"),
            "answer_id": eintrag.get("answer_id"),
            "answer_score": eintrag.get("answer_score"),
            "answer_autor": eintrag.get("answer_author"),
        })

    return dokumente


# --- Validierung

def validiere(dokumente: list[dict], quelle: str):
    fehlender_text = [d["id"] for d in dokumente if not d["text"]]
    fehlende_id = sum(1 for d in dokumente if not d.get("id"))
    laengen = [len(d["text"]) for d in dokumente]
    print(f"\n--- Validierung Quelle {quelle} ---")
    print(f"Anzahl Dokumente: {len(dokumente)}")
    print(f"Dokumente ohne Text: {len(fehlender_text)} {fehlender_text[:5]}")
    print(f"Dokumente ohne id: {fehlende_id}")
    if laengen:
        print(f"Textlaenge: min={min(laengen)}, max={max(laengen)}, "
              f"durchschnitt={sum(laengen) / len(laengen):.0f} Zeichen")


def main():
    print("Baue Quelle A ...")
    a_dokumente = baue_quelle_a_dokumente()
    validiere(a_dokumente, "A")
    with open(OUTPUT_A, "w", encoding="utf-8") as f:
        json.dump(a_dokumente, f, ensure_ascii=False, indent=2)
    print(f"Gespeichert: {OUTPUT_A}")

    print("\nBaue Quelle B ...")
    b_dokumente = baue_quelle_b_dokumente()
    validiere(b_dokumente, "B")
    with open(OUTPUT_B, "w", encoding="utf-8") as f:
        json.dump(b_dokumente, f, ensure_ascii=False, indent=2)
    print(f"Gespeichert: {OUTPUT_B}")

    # Nur die gemeinsamen Kernfelder muessen in beiden Quellen vorhanden sein.
    keys_a = set(a_dokumente[0].keys())
    keys_b = set(b_dokumente[0].keys())
    fehlend_a = KERNFELDER - keys_a
    fehlend_b = KERNFELDER - keys_b
    if fehlend_a or fehlend_b:
        print(f"\nWARNUNG: Kernfelder fehlen. In A fehlt: {fehlend_a}, in B fehlt: {fehlend_b}")
    else:
        print("\nAlle Kernfelder in A und B vorhanden. OK.")

    # Aufloesungsstatistik der Querverweise
    gesamt = XREF_STATS["gesamt"]
    if gesamt:
        print("\n--- Xref-Aufloesungsstatistik (Quelle A) ---")
        print(f"Gesamt gefundene <xref>-Verweise: {gesamt}")
        print(f"  ueber ID-Titel-Map aufgeloest: {XREF_STATS['aus_map']} "
              f"({100 * XREF_STATS['aus_map'] / gesamt:.1f} %)")
        print(f"  ueber Linkend-Heuristik aufgeloest: {XREF_STATS['aus_heuristik']} "
              f"({100 * XREF_STATS['aus_heuristik'] / gesamt:.1f} %)")
        print(f"  nicht aufloesbar (leer geblieben): {XREF_STATS['leer']} "
              f"({100 * XREF_STATS['leer'] / gesamt:.1f} %)")


if __name__ == "__main__":
    main()