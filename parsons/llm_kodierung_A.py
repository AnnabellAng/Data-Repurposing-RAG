"""LLM-Kodierung von Quelle A (Erstellungskontext bzw. Kontextabhaengigkeit) mit qwen3.5:9b ueber Ollama.
Liest je Zeile der Metadaten-CSV die zugehoerige .sgml-Datei und schickt Metadaten und Text an das Modell.
MODE = "inspect" prueft die Dateizuordnung, MODE = "run" kodiert alle Dateien (fortsetzbar)."""

import os
import re
import csv
import json
import time
import requests

try:
    from tqdm import tqdm
    TQDM_VERFUEGBAR = True
except ImportError:
    TQDM_VERFUEGBAR = False
    print("Hinweis: 'tqdm' nicht installiert (pip install tqdm) - laeuft auch ohne, "
          "aber ohne echte Fortschrittsanzeige.\n")

# --- KONFIGURATION - HIER ANPASSEN

MODE = "run"  # "inspect" | "run"

# Pfade relativ zum Repository
REPO_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_A")

# Ordner mit quelle_A_docs, quelle_A_docs_ref, quelle_A_docs_func
BASE_DIR = ROHDATEN

METADATEN_CSV = os.path.join(BASE_DIR, "kategorisierung.csv")

# Indikator waehlen: Prompt und Ergebnisdatei passend setzen
# (erstellungskontext.txt -> erstellungskontext_A.csv, kontextabhaengigkeit.txt -> kontextabhaengigkeit_A.csv)
PROMPT_FILE = os.path.join(REPO_DIR, "parsons", "prompts", "erstellungskontext.txt")
OUTPUT_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "erstellungskontext_A.csv")

# Zuordnung ueber das "pfad"-Feld: "/ref/" bzw. "/func/", sonst Kapitel-Ordner.
ORDNER_DOCS = "quelle_A_docs"
ORDNER_REF = "quelle_A_docs_ref"
ORDNER_FUNC = "quelle_A_docs_func"

MODEL = "qwen3.5:9b"
TEMPERATURE = 0
SEED = 42
LIMIT = None  # z. B. 10 zum kurzen Testen, None = alle 431 Dateien verarbeiten

VERBOSE = True  # True = pro Eintrag ID, Score und (gekuerzte) Begruendung anzeigen

# Lange Kapitel werden nach MAX_TEXT_ZEICHEN abgeschnitten (fuer den Indikator reicht der Anfang).
MAX_TEXT_ZEICHEN = 12000
NUM_CTX = 8192  # Ollama-Kontextfenster - Default (2048) waere fuer ganze Kapitel zu klein

# Grosszuegig, weil qwen3.5 zuerst denkt und sonst content leer bleibt.
NUM_PREDICT = 8192
REQUEST_TIMEOUT = 600  # Sekunden - Denkphase kann eine Weile dauern

# Thinking abschalten? Siehe llm_kodierung_B.py fuer die ausfuehrliche Erklaerung des
# bekannten Ollama-Bugs bei think=False + erzwungenem JSON-Schema.
THINK = False

OLLAMA_URL = "http://localhost:11434/api/chat"

SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "enum": [0, 1, 2]},
        "begruendung": {"type": "string"},
    },
    "required": ["score", "begruendung"],
}

# --- HILFSFUNKTIONEN: DATEISTRUKTUR (Metadaten-CSV + Unterordner)


ALLE_ORDNER = [ORDNER_DOCS, ORDNER_REF, ORDNER_FUNC]


def ordner_aus_pfad(pfad):
    """Leitet den Unterordner aus dem 'pfad'-Feld ab."""
    pfad_norm = (pfad or "").replace("\\", "/")
    if "/ref/" in pfad_norm:
        return ORDNER_REF
    if "/func/" in pfad_norm:
        return ORDNER_FUNC
    if pfad_norm:
        return ORDNER_DOCS
    return None


def finde_ordner(dateiname, pfad_hinweis):
    """Findet den Unterordner, in dem die Datei tatsaechlich liegt."""
    gefunden = [o for o in ALLE_ORDNER if os.path.exists(os.path.join(BASE_DIR, o, dateiname))]

    if len(gefunden) == 1:
        return gefunden[0]

    hinweis = ordner_aus_pfad(pfad_hinweis)
    if hinweis and hinweis in gefunden:
        return hinweis
    if hinweis:
        return hinweis
    if gefunden:
        return gefunden[0]
    return ORDNER_DOCS


def lade_records():
    """Liest die Metadaten-CSV und ergaenzt den lokalen Dateipfad."""
    with open(METADATEN_CSV, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, delimiter=";")
        records = list(reader)
    if records and len(records[0]) == 1:
        # Fallback: Komma statt Semikolon.
        with open(METADATEN_CSV, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=",")
            records = list(reader)

    # Gleichnamige Dateien in mehreren Ordnern (z. B. allfiles.sgml) bekommen je einen freien Ordner.
    vergeben = set()
    mehrdeutig = []
    for r in records:
        dateiname = (r.get("dateiname") or "").strip()
        r["dateiname"] = dateiname
        gefunden = [o for o in ALLE_ORDNER
                    if os.path.exists(os.path.join(BASE_DIR, o, dateiname))]
        hinweis = ordner_aus_pfad(r.get("pfad"))
        kandidaten = [o for o in gefunden if (o, dateiname) not in vergeben]

        if hinweis in kandidaten:
            ordner = hinweis                      # 'pfad' eindeutig -> nutzen
        elif kandidaten:
            ordner = kandidaten[0]                # naechster noch freier Ordner
        else:
            ordner = finde_ordner(dateiname, r.get("pfad"))  # Datei fehlt -> alter Weg

        if len(gefunden) > 1:
            mehrdeutig.append(f"{ordner}/{dateiname}")
        vergeben.add((ordner, dateiname))
        r["_ordner"] = ordner
        r["_lokaler_pfad"] = os.path.join(BASE_DIR, ordner, dateiname)

    if mehrdeutig:
        print(f"Hinweis: Dateinamen in mehreren Ordnern, jeweils eigener Ordner "
              f"zugeordnet: {sorted(mehrdeutig)}")

    # Abgleich mit der Festplatte: jede .sgml-Datei genau einmal?
    ids = [f"{r['_ordner']}/{r['dateiname']}" for r in records]
    doppelt = sorted({i for i in ids if ids.count(i) > 1})
    if doppelt:
        raise SystemExit(f"ABBRUCH: doppelte IDs nach Zuordnung: {doppelt}")
    auf_platte = {
        f"{o}/{f}" for o in ALLE_ORDNER if os.path.isdir(os.path.join(BASE_DIR, o))
        for f in os.listdir(os.path.join(BASE_DIR, o)) if f.endswith(".sgml")
    }
    ohne_metadaten = sorted(auf_platte - set(ids))
    if ohne_metadaten:
        print(f"WARNUNG: {len(ohne_metadaten)} Datei(en) liegen auf der Platte, stehen "
              f"aber nicht in der Metadaten-CSV und werden NICHT bewertet: "
              f"{ohne_metadaten}")

    return records


def hole_id(record, index):
    """Eindeutige ID aus Ordner und Dateiname."""
    if record.get("_ordner") and record.get("dateiname"):
        return f"{record['_ordner']}/{record['dateiname']}"
    return str(index)


def baue_text(record):
    """Metadaten-Kopf plus Dateiinhalt (gekuerzt auf MAX_TEXT_ZEICHEN)."""
    pfad = record.get("_lokaler_pfad")
    if not pfad or not os.path.exists(pfad):
        return ""

    with open(pfad, "r", encoding="utf-8", errors="replace") as f:
        inhalt = f.read()

    if MAX_TEXT_ZEICHEN and len(inhalt) > MAX_TEXT_ZEICHEN:
        inhalt = inhalt[:MAX_TEXT_ZEICHEN] + "\n\n[... Text gekuerzt, Datei ist laenger ...]"

    meta_kopf = (
        f"Dateiname: {record.get('dateiname', '')}\n"
        f"Letzte Aenderung: {record.get('letzte_aenderung_datum', '')}\n"
        f"Letzter Autor: {record.get('letzter_autor', '')}\n"
        f"Quelle: {record.get('quelle_url', '')}\n"
    )
    return meta_kopf + "\n" + inhalt


# --- HILFSFUNKTIONEN: PROMPT / OLLAMA (identisch zu llm_kodierung_B.py)


def lade_prompt_template():
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        return f.read()


def extrahiere_json(content):
    """Striktes JSON-Parsing, sonst Suche nach dem ersten JSON-Objekt."""
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        treffer = re.search(r"\{.*\}", content, re.DOTALL)
        if treffer:
            return json.loads(treffer.group(0))
        raise


def classify(text, prompt_template, retries=3):
    prompt = prompt_template.replace("{text}", text)
    payload = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "options": {
            "temperature": TEMPERATURE,
            "seed": SEED,
            "num_predict": NUM_PREDICT,
            "num_ctx": NUM_CTX,
        },
        "format": SCHEMA,
        "think": THINK,
        "stream": False,
    }
    for attempt in range(retries):
        roh_antwort = None
        content = None
        thinking = None
        try:
            r = requests.post(OLLAMA_URL, json=payload, timeout=REQUEST_TIMEOUT)
            roh_antwort = r.text
            r.raise_for_status()
            message = r.json()["message"]
            content = message.get("content")
            thinking = message.get("thinking")

            if not content:
                raise ValueError("Leeres 'content'-Feld erhalten")

            parsed = extrahiere_json(content)
            if "score" in parsed and "begruendung" in parsed:
                return parsed
            print(f"  Versuch {attempt + 1}: LLM-JSON hat nicht die erwarteten Felder.")
            print(f"    LLM-Output (content): {content!r}")
        except Exception as e:
            print(f"  Versuch {attempt + 1} fehlgeschlagen: {e}")
            if content:
                print(f"    LLM-Output (content), das nicht als JSON mit score/begruendung "
                      f"geparst werden konnte: {content!r}")
            elif thinking:
                print(f"    'content' war leer, aber 'thinking' enthaelt etwas "
                      f"(vermutlich Token-Budget zu knapp, NUM_PREDICT erhoehen):")
                print(f"    thinking (letzte 500 Zeichen): ...{thinking[-500:]!r}")
            elif roh_antwort is not None:
                print(f"    Rohe HTTP-Antwort von Ollama (kein 'content'-Feld gefunden): "
                      f"{roh_antwort[:1000]!r}")
            else:
                print("    Keine Antwort vom Ollama-Server erhalten "
                      "(Verbindungsfehler - laeuft 'ollama serve'?).")
            time.sleep(2)
    return {"score": None, "begruendung": "FEHLER: keine gueltige Antwort erhalten"}


def bereinige_output_csv():
    """Entfernt fehlgeschlagene Eintraege, damit sie neu kodiert werden."""
    if not os.path.exists(OUTPUT_CSV):
        return set()
    with open(OUTPUT_CSV, "r", encoding="utf-8", newline="") as f:
        zeilen = list(csv.DictReader(f))

    behalten, gesehen, entfernt = [], set(), []
    for z in zeilen:
        gueltig = str(z.get("score", "")).strip() in ("0", "1", "2")
        if gueltig and z["id"] not in gesehen:
            behalten.append(z)
            gesehen.add(z["id"])
        else:
            entfernt.append(z["id"])

    if entfernt:
        sicherung = OUTPUT_CSV + ".bak"
        os.replace(OUTPUT_CSV, sicherung)
        with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["id", "score", "begruendung"])
            writer.writeheader()
            for z in behalten:
                writer.writerow({k: z.get(k, "") for k in ("id", "score", "begruendung")})
        print(f"{len(entfernt)} fehlerhafte/doppelte Zeile(n) entfernt und werden neu "
              f"bewertet: {entfernt}  (Original gesichert als {sicherung})")
    return gesehen


# --- MODI


def modus_inspect():
    records = lade_records()
    print(f"{len(records)} Eintraege gefunden in:\n  {METADATEN_CSV}\n")
    if not records:
        print("Keine Eintraege gefunden - Pfad zur Metadaten-CSV pruefen.")
        return
    erster = records[0]
    print("Felder in der Metadaten-CSV:", list(erster.keys()))

    gefundene_id = hole_id(erster, 0)
    print(f"\n-> Erkannte ID: {gefundene_id}")
    print(f"-> Aufgeloester lokaler Pfad: {erster['_lokaler_pfad']}")
    print(f"-> Datei existiert: {os.path.exists(erster['_lokaler_pfad'])}")

    gefundener_text = baue_text(erster)
    print(f"-> Gelesene Zeichenanzahl (inkl. Metadaten-Kopf): {len(gefundener_text)}")
    print(f"-> Textanfang (erste 500 Zeichen):\n{gefundener_text[:500]!r}")

    fehlend = sum(1 for r in records if not os.path.exists(r["_lokaler_pfad"]))
    if fehlend:
        print(f"\nWARNUNG: {fehlend} von {len(records)} Dateien wurden unter dem "
              f"aufgeloesten Pfad NICHT gefunden. BASE_DIR pruefen!")
    else:
        print(f"\nAlle {len(records)} Dateien wurden gefunden - MODE = 'run' setzen.")


def modus_run():
    records = lade_records()
    if LIMIT:
        records = records[:LIMIT]
    prompt_template = lade_prompt_template()

    bereits_verarbeitet = bereinige_output_csv()

    anzahl_neu = sum(1 for i, r in enumerate(records) if hole_id(r, i) not in bereits_verarbeitet)
    anzahl_uebersprungen = len(records) - anzahl_neu
    if anzahl_uebersprungen:
        print(f"{anzahl_uebersprungen} bereits vorhandene Eintraege werden uebersprungen "
              f"(schon in {OUTPUT_CSV}).")

    if TQDM_VERFUEGBAR:
        iterator = tqdm(list(enumerate(records)), total=len(records), unit="Datei",
                         desc="Klassifiziere")
        ausgeben = tqdm.write
    else:
        iterator = enumerate(records)
        ausgeben = print

    neu_datei = not os.path.exists(OUTPUT_CSV)
    with open(OUTPUT_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if neu_datei:
            writer.writerow(["id", "score", "begruendung"])

        try:
            for i, record in iterator:
                rec_id = hole_id(record, i)
                if rec_id in bereits_verarbeitet:
                    continue

                text = baue_text(record)
                if not text:
                    ausgeben(f"WARNUNG: Datei fuer {rec_id} nicht gefunden/leer "
                             f"({record.get('_lokaler_pfad')}), uebersprungen.")
                    continue

                ergebnis = classify(text, prompt_template)

                if VERBOSE:
                    begruendung_kurz = (ergebnis["begruendung"] or "")[:120]
                    ausgeben(f"[{i + 1}/{len(records)}] id={rec_id}  score={ergebnis['score']}  "
                             f"begruendung=\"{begruendung_kurz}\"")
                elif not TQDM_VERFUEGBAR:
                    ausgeben(f"[{i + 1}/{len(records)}] {rec_id}: score={ergebnis['score']}")

                writer.writerow([rec_id, ergebnis["score"], ergebnis["begruendung"]])
                f.flush()
        except KeyboardInterrupt:
            f.flush()
            print(f"\nAbgebrochen (Strg+C) bei Eintrag {i + 1}/{len(records)} (id={rec_id}).")
            print(f"Bisherige Ergebnisse gespeichert in {OUTPUT_CSV} - "
                  f"beim naechsten Start wird hier fortgesetzt.")
            return

    print(f"\nFertig -> {OUTPUT_CSV}")


# --- MAIN

if __name__ == "__main__":
    if MODE == "inspect":
        modus_inspect()
    elif MODE == "run":
        modus_run()
    else:
        print("Unbekannter MODE. Bitte 'inspect' oder 'run' setzen.")