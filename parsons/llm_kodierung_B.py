"""LLM-Kodierung von Quelle B (Kontextabhaengigkeit bzw. Erstellungskontext) mit qwen3.5:9b ueber Ollama.
Prompt kommt aus PROMPT_FILE, Ergebnis (id, score, begruendung) nach OUTPUT_CSV.
MODE = "inspect" zeigt die Feldnamen, MODE = "run" kodiert alle Eintraege (fortsetzbar)."""

import os
import json
import re
import csv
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
ROHDATEN = os.path.join(REPO_DIR, "rag", "daten", "00_rohdaten", "quelle_B")

# Welche Datei soll ausgewertet werden? Manuell auswaehlen/aendern:
INPUT_JSON = os.path.join(ROHDATEN, "korpus.json")

# Indikator waehlen: Prompt und Ergebnisdatei passend setzen
# (kontextabhaengigkeit.txt -> kontextabhaengigkeit_B.csv, erstellungskontext.txt -> erstellungskontext_B.csv)
PROMPT_FILE = os.path.join(REPO_DIR, "parsons", "prompts", "kontextabhaengigkeit.txt")

# Wohin die Ergebnisse geschrieben werden
OUTPUT_CSV = os.path.join(REPO_DIR, "parsons", "ergebnisse", "kontextabhaengigkeit_B.csv")

# Moegliche Feldnamen fuer ID bzw. Text, der Reihe nach probiert.
ID_FELDER = ["id", "question_id", "frage_id", "post_id", "answer_id"]
TEXT_FELDER = [
    "title", "titel", "question_text", "frage_text",
    "body", "text", "content", "inhalt",
    "answer_text", "antwort_text", "accepted_answer",
]

MODEL = "qwen3.5:9b"
TEMPERATURE = 0
SEED = 42
LIMIT = None  # z. B. 10 zum kurzen Testen, None = alle Eintraege in der Datei verarbeiten

VERBOSE = True  # True = pro Eintrag ID, Score und (gekuerzte) Begruendung anzeigen

# Grosszuegig, weil qwen3.5 zuerst denkt und sonst content leer bleibt.
NUM_PREDICT = 8192
REQUEST_TIMEOUT = 600  # Sekunden - Denkphase kann eine Weile dauern

# think=False ist schneller, aber Ollama ignoriert dann das JSON-Schema (daher extrahiere_json).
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

# --- HILFSFUNKTIONEN


def lade_prompt_template():
    with open(PROMPT_FILE, "r", encoding="utf-8") as f:
        return f.read()


def lade_records():
    with open(INPUT_JSON, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict):
        # auch einzelnes Objekt oder Objekt mit Liste
        for key in ("items", "results", "data", "posts", "threads"):
            if key in data and isinstance(data[key], list):
                return data[key]
        return [data]
    return data


def baue_text(record):
    teile = []
    for feld in TEXT_FELDER:
        val = record.get(feld)
        if val:
            teile.append(str(val))
    return "\n\n".join(teile)


def hole_id(record, index):
    for feld in ID_FELDER:
        if feld in record and record[feld]:
            return str(record[feld])
    return str(index)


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
        "options": {"temperature": TEMPERATURE, "seed": SEED, "num_predict": NUM_PREDICT},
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
            roh_antwort = r.text  # komplette HTTP-Antwort, fuer Debugging falls was schiefgeht
            r.raise_for_status()
            message = r.json()["message"]
            content = message.get("content")  # das eigentliche Antwort-Feld
            thinking = message.get("thinking")  # interner Gedankengang von Qwen3.5, falls vorhanden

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
    print(f"{len(records)} Eintraege gefunden in:\n  {INPUT_JSON}\n")
    if not records:
        print("Keine Eintraege gefunden - Datei/Pfad pruefen.")
        return
    erster = records[0]
    print("Felder im ersten Eintrag:", list(erster.keys()))
    print("\nErster Eintrag (gekuerzt):")
    print(json.dumps(erster, ensure_ascii=False, indent=2)[:1500])

    gefundene_id = hole_id(erster, 0)
    gefundener_text = baue_text(erster)
    print(f"\n-> Erkannte ID: {gefundene_id}")
    print(f"-> Erkannter Text (erste 300 Zeichen): {gefundener_text[:300]!r}")
    print("\nWenn ID/Text oben leer oder falsch sind: ID_FELDER / TEXT_FELDER im")
    print("Skript anhand der oben aufgelisteten echten Feldnamen anpassen.")
    print("Passt es -> MODE = 'run' setzen.")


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
        iterator = tqdm(list(enumerate(records)), total=len(records), unit="Eintrag",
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
                    ausgeben(f"WARNUNG: kein Text fuer ID {rec_id} gefunden, uebersprungen.")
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