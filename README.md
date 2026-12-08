# Digitaler Anhang – Code

Code und Daten zur Masterarbeit „Ist Data Repurposing für KI relevant? Eine empirische Untersuchung am Beispiel von RAG-gestütztem Wissensmanagement“. Quelle A ist die PostgreSQL-Dokumentation (Data Reuse), Quelle B sind Stack-Overflow-Threads (Data Repurposing). Beide dienen als Wissensquelle einer RAG-Pipeline. Bedingung C beantwortet dieselben Fragen ohne Kontext.

## Von der Arbeit zur Datei

Wo die Werte der Tabellen und Abbildungen der Arbeit herkommen. Alle Pfade gelten ab dem Hauptordner.

| Arbeit | Skript | Ergebnis |
|---|---|---|
| Abbildung 3 | `fragenkatalog/abbildung_aehnlichkeit_schwelle.py` | `fragenkatalog/ergebnisse/abbildung_aehnlichkeit_schwelle.png` |
| Abbildung 4, Tabelle 23 | `fragenkatalog/abbildungen_themenabdeckung.py` | `fragenkatalog/ergebnisse/abbildung_fragenkatalog_kumulativ.png`, Grundlage `themen_uebersicht_A_B.csv` |
| Abbildung 5 | `auswertung/abbildung_differenzen.py` | `auswertung/ergebnisse/abb_vergleich_ki.png` |
| Tabelle 4 | `parsons/indikatoren_je_frage.py` | `parsons/ergebnisse/indikatoren_gesamt_vs_abgerufen.csv` (Spalte `mittel_gesamt`). Die Korpuskonstanten sind nicht berechnet (Abschnitt 4.3.1) |
| Tabelle 5 | `auswertung/kontext_kennzahlen.py` | `auswertung/ergebnisse/kontext_kennzahlen.json` (`context_recall_verteilung`), Kodierung in `auswertung/eingabe/kontextabdeckung_kodierung.csv` |
| Tabelle 6 | `auswertung/kontext_kennzahlen.py` | `auswertung/ergebnisse/kontext_kennzahlen.json` (`kontext_umfang`) |
| Tabelle 7 | `auswertung/hauptauswertung.py` | `auswertung/ergebnisse/ergebnisse.json` (`deskriptiv`) |
| Tabelle 8 | `auswertung/hauptauswertung.py` | `ergebnisse.json` (`deskriptiv.<Bedingung>.nach_fragetyp`) |
| Tabelle 9 | `auswertung/hauptauswertung.py` | `ergebnisse.json` (`A_vs_B_themen`, `A_vs_C_themen`, `B_vs_C_themen`) |
| Tabelle 10 | `auswertung/hauptauswertung.py` | `ergebnisse.json` (`laengenquartile`) |
| Tabelle 11 | `auswertung/hauptauswertung.py` | `ergebnisse.json` (`A_vs_B_themen`, `A_vs_B_fragen`, `A_vs_B_ohne_vorwissen_themen`, `A_vs_B_ohne_vorwissen_fragen`) |
| Tabelle 12 | `auswertung/hauptauswertung.py` | `ergebnisse.json` (`kontextabdeckung_x_korrektheit`) |
| Tabelle 13 | manuell | `auswertung/eingabe/fehleranalyse_stichprobe.xlsx` |
| Tabelle 14 | `parsons/indikatoren_je_frage.py` | `parsons/ergebnisse/indikatoren_gesamt_vs_abgerufen.csv` |
| Tabelle 15 | `parsons/korrelationen.py` | `parsons/ergebnisse/korrelationen.csv` |
| Tabelle 27 (Anhang VIII) | manuell, Ablauf in `fragenkatalog/erstellung/` | `rag/daten/04_fragenkatalog/fragenkatalog.json`, Referenzantworten geprüft in `fragenkatalog/referenztests/ergebnis.txt` |
| Tabelle 28 (Anhang IX) | `bewertung/uebereinstimmung.py` | Ausgabe auf der Konsole aus `bewertung/ausgabe/urteile_validierung_v2.jsonl` und `bewertung/eingabe/referenz_validierung.csv`, Wiederholung mit `urteile_validierung_v2_lauf2.jsonl` |
| Validierung der LLM-Kodierung (4.3.2) | manuell | `parsons/eingabe/validierung_llm_kodierung.csv` |
| Prompts (Anhang V, VI, VII, IX.1) | | `parsons/prompts/`, `rag/konfiguration.yaml`, `fragenkatalog/erstellung/prompts/`, `bewertung/prompts/system_v2.txt` |

Die Stichproben für Fehleranalyse, Kalibrierung und Validierung wurden einmalig gezogen und liegen als Dateien bei. Die Ziehung selbst ist nicht als Skript enthalten.

## Ordner

Die Ordner sind alphabetisch sortiert, dahinter stehen die zugehörigen Kapitel der Arbeit. In jedem Ordner liegen die Skripte oben, Eingaben in `eingabe/` und Ergebnisse in `ergebnisse/` bzw. `ausgabe/`.

```
.
├── auswertung/      5.3, 5.4        Statistische Auswertung
├── bewertung/       4.7             Bewertung der Antworten durch das Bewertungsmodell
├── fragenkatalog/   4.6             Themenabdeckung, Fragenerstellung, Prüfung der Referenzantworten
├── parsons/         4.3, 5.1, 5.5   Parsons-Indikatoren und explorative Rückführung
└── rag/             4.2 bis 4.5     Datenerhebung, Datenvorbereitung, RAG-Pipeline und Experiment
    ├── daten/                       00_rohdaten bis 05_experiment
    ├── skripte/
    └── konfiguration.yaml
```

## Voraussetzungen

- Python 3.10, Pakete: `pip install -r requirements.txt`
- Ollama 0.40.6 mit `qwen3.5:9b`, Quantisierung Q4_K_M (Generierung und LLM-Kodierung). Die Version stammt aus `rag/daten/05_experiment/experiment_ergebnisse_meta.json`.
- Embedding-Modell `Qwen/Qwen3-Embedding-0.6B` (wird beim ersten Lauf von Hugging Face geladen)
- Bewertungsmodell `gpt-6.1-sol` mit Reasoning `medium`, Bewertungsprompt v2, über die OpenAI Batch-API. API-Schlüssel: `export OPENAI_API_KEY=...`
- Docker mit dem offiziellen Image `postgres:18` für `fragenkatalog/referenztests/`. Getestet wurde gegen PostgreSQL 18.6 (siehe `ergebnis.txt`).

Einstellungen der Pipeline (Modelle, Chunkgröße, k, Sampling, Pfade) stehen in `rag/konfiguration.yaml`. Alle Pfade sind relativ zum Repository angegeben, die Skripte lassen sich aus jedem Ordner starten.

## Ausführung

Die Schritte folgen den Kapiteln der Arbeit. Alle Befehle werden im Hauptordner ausgeführt. Alle Zwischen- und Endergebnisse liegen bei, jeder Schritt lässt sich daher einzeln nachvollziehen, ohne die vorherigen neu auszuführen. Die Kommentare nennen die Ausgabe und die Tabelle oder Abbildung der Arbeit. Was die Skripte im Einzelnen tun, steht unter „Skripte und Dateien je Ordner“.

```bash
# Kap. 4.2 Datenquellen
python rag/skripte/erhebung_quelle_b.py           # -> quelle_B_output/ (nachträglich formuliert, neuer Lauf liefert keinen identischen Korpus)

# Kap. 4.3 Parsons-Indikatoren je Dokument
python parsons/format_maschinenlesbarkeit_A.py    # -> parsons/ergebnisse/format_maschinenlesbarkeit_A.csv
python parsons/format_maschinenlesbarkeit_B.py    # -> parsons/ergebnisse/format_maschinenlesbarkeit_B.csv
python parsons/granularitaet_A.py                 # -> parsons/ergebnisse/granularitaet_A.csv
python parsons/granularitaet_B.py                 # -> parsons/ergebnisse/granularitaet_B.csv
python parsons/schemabindung_A.py                 # -> parsons/ergebnisse/schemabindung_A.csv
python parsons/autorenschaft_B.py                 # -> parsons/ergebnisse/autorenschaft_B.csv
python parsons/llm_kodierung_A.py                 # -> parsons/ergebnisse/erstellungskontext_A.csv, kontextabhaengigkeit_A.csv (zwei Läufe, PROMPT_FILE und OUTPUT_CSV im Skript umstellen)
python parsons/llm_kodierung_B.py                 # -> parsons/ergebnisse/erstellungskontext_B.csv, kontextabhaengigkeit_B.csv (ebenso)

# Kap. 4.4 Datenvorbereitung
python rag/skripte/vereinheitlichung.py           # -> rag/daten/01_vereinheitlicht/
python rag/skripte/chunking.py                    # -> rag/daten/02_chunks/

# Kap. 4.5.1 Embedding
python rag/skripte/embedding.py                   # -> rag/daten/03_embeddings/

# Kap. 4.6 Fragenkatalog
python fragenkatalog/themenaehnlichkeit.py                 # -> fragenkatalog/ergebnisse/ (4.6.1)
python fragenkatalog/abbildung_aehnlichkeit_schwelle.py    # -> Abbildung 3
python fragenkatalog/abbildungen_themenabdeckung.py        # -> Abbildung 4, Tabelle 23 (4.6.2)
# 4.6.4 Frageformulierung: manuell mit den Prompts in fragenkatalog/erstellung/ -> rag/daten/04_fragenkatalog/fragenkatalog.json
bash fragenkatalog/referenztests/referenzantworten_pruefen.sh   # -> fragenkatalog/referenztests/ergebnis.txt (4.6.5, Docker, siehe ANLEITUNG.txt)

# Kap. 4.5.2 Durchführung (nach 4.6, weil das Experiment den Fragenkatalog braucht)
python rag/skripte/vortest_presence_penalty.py    # -> rag/daten/05_experiment/vortest_presence_penalty.md
python rag/skripte/experiment.py                  # -> rag/daten/05_experiment/ (990 Antworten)

# Kap. 4.7 Bewertung (Ablauf mit Kalibrierung, Validierung und Hauptlauf: bewertung/LIESMICH.md)
python bewertung/bewertung_ausfuehren.py fetch haupt   # -> bewertung/ausgabe/urteile_haupt_v2.jsonl
python bewertung/uebereinstimmung.py bewertung/ausgabe/urteile_validierung_v2.jsonl bewertung/eingabe/referenz_validierung.csv   # -> Tabelle 28

# Kap. 5.3 Retrieval-Ebene
python auswertung/kontext_kennzahlen.py           # -> auswertung/ergebnisse/kontext_kennzahlen.json (Tabellen 5, 6)

# Kap. 5.4 Antwortqualität
python auswertung/antworten_zusammenfuehren.py    # -> auswertung/ergebnisse/vor_korrektur/
python auswertung/hauptauswertung.py              # -> auswertung/ergebnisse/ergebnisse.json (Tabellen 7 bis 12)
python auswertung/abbildung_differenzen.py        # -> Abbildung 5
# Tabelle 13 (5.4.6): manuell, auswertung/eingabe/fehleranalyse_stichprobe.xlsx

# Kap. 5.1 und 5.5 Parsons-Charakterisierung und explorative Rückführung (braucht das Retrieval-Log aus 4.5.2 und die Auswertung aus 5.4)
python parsons/indikatoren_zusammenfuehren.py     # -> parsons/ergebnisse/indikatoren_je_dokument.csv (Grundlage Tabelle 4)
python parsons/indikatoren_je_frage.py            # -> parsons/ergebnisse/indikatoren_je_frage.csv, indikatoren_gesamt_vs_abgerufen.csv (Tabelle 14)
python parsons/korrelationen.py                   # -> parsons/ergebnisse/korrelationen.csv (Tabelle 15)
```


## Skripte und Dateien je Ordner

Die Einträge stehen in derselben Reihenfolge wie im Ordner (erst Unterordner, dann Dateien, jeweils alphabetisch). Die Reihenfolge der Ausführung steht oben unter „Ausführung“. Von Hand erstellte Dateien sind mit *(manuell)* gekennzeichnet.

### auswertung/

| Datei / Ordner | Inhalt |
|---|---|
| `eingabe/enthaltungen_korrekturen.xlsx` | *(manuell)* Entscheidungen zu den 33 vom Bewertungsmodell markierten Enthaltungen (9 bestätigt, 24 regulär kodiert) |
| `eingabe/enthaltungen_zur_sichtung.csv` | *(manuell)* Sichtungsliste der Enthaltungen |
| `eingabe/fehleranalyse_stichprobe.xlsx` | *(manuell)* Herkunft der Falschaussagen: Zufallsstichprobe von 30 Falschaussagen (Startwert 20261106) mit Kontext, Begründung und Kategorie (Tabelle 13) |
| `eingabe/kontextabdeckung_kodierung.csv` | *(manuell)* Kodierung des Context Recall (132 Retrieval-Ergebnisse) |
| `ergebnisse/vor_korrektur/` | Stand vor der Korrektur der Enthaltungen: `antworten_lang.csv`, `ergebnisse.json`, `fragen_aggregat.csv`, `themen_aggregat.csv` |
| `ergebnisse/abb_vergleich_ki.png` | Forest-Plot der Differenzen zwischen den Bedingungen (Abbildung 5) |
| `ergebnisse/antworten.csv` | Eine Zeile je Antwort (990) mit den kodierten Werten nach Korrektur der Enthaltungen: Bedingung, Lauf, Thema, Fragetyp, Korrektheit, Falschaussage (ja/nein und Anzahl), Enthaltung, Alternative, Länge von Antwort und Kontext, Context Recall und ein Kennzeichen für die 33 gesichteten Antworten. Der Antworttext steht in `rag/daten/05_experiment/experiment_ergebnisse.jsonl`, die Begründungen des Bewertungsmodells in `bewertung/ausgabe/urteile_haupt_v2.jsonl` |
| `ergebnisse/ergebnisse.json` | Kennzahlen aus Kapitel 5.3 und 5.4. Zuordnung der Schlüssel zu den Tabellen: `deskriptiv` → Tabelle 7, `deskriptiv.<Bedingung>.nach_fragetyp` → Tabelle 8, `A_vs_B_themen`, `A_vs_C_themen`, `B_vs_C_themen` → Tabelle 9, `laengenquartile` → Tabelle 10, `A_vs_B_themen`, `A_vs_B_fragen`, `A_vs_B_ohne_vorwissen_themen`, `A_vs_B_ohne_vorwissen_fragen` → Tabelle 11, `kontextabdeckung_x_korrektheit` → Tabelle 12. Dazu `korrekturen` und `enthaltungen` (Sichtung der Enthaltungen) |
| `ergebnisse/fragen_aggregat.csv` | Mittelwerte je Frage und Bedingung |
| `ergebnisse/kontext_kennzahlen.json` | Context Recall (Tabelle 5), Vergleich A/B und Umfang des Kontexts (Tabelle 6) |
| `ergebnisse/themen_aggregat.csv` | Mittelwerte je Thema und Bedingung |
| `abbildung_differenzen.py` | Erzeugt den Forest-Plot (Abbildung 5) |
| `antworten_zusammenfuehren.py` | Führt Urteile, Experimentergebnisse und Context Recall zusammen (Stand vor der Korrektur der Enthaltungen) |
| `hauptauswertung.py` | Hauptauswertung mit korrigierten Enthaltungen: Aggregation, Wilcoxon-Tests mit Holm-Korrektur, Bootstrap-KI, Vorzeichentest, Sensitivitätsanalysen (Tabellen 7 bis 12). Mit `--ohne` entsteht in `ergebnisse/kontrolle_ohne_korrektur/` ein Kontrolllauf ohne die Korrektur |
| `kontext_kennzahlen.py` | Context Recall je Quelle und Fragetyp, Vergleich A/B, Umfang und Herkunft des abgerufenen Kontexts (Tabellen 5 und 6) |

### bewertung/

| Datei / Ordner | Inhalt |
|---|---|
| `ausgabe/batch/` | Batch-Anfragen (`batch_*.jsonl`), Rohantworten der API (`*_raw.jsonl`) und Status (`*_state.json`) je Lauf |
| `ausgabe/urteile_haupt_v2.jsonl` | Urteile des Hauptlaufs vom 25.10.2026 (990 Antworten, Prompt v2): Enthaltung, Korrektheit mit Begründung, falsche Aussagen, Alternative |
| `ausgabe/urteile_kalibrierung_v1.jsonl`, `urteile_kalibrierung_v2.jsonl` | Urteile der Kalibrierung mit Prompt v1 und v2 (27 Antworten) |
| `ausgabe/urteile_validierung_v2.jsonl` | Urteile der Validierung (45 Antworten) |
| `ausgabe/urteile_validierung_v2_lauf2.jsonl` | Zweiter Validierungslauf für die Wiederholungsübereinstimmung (Tabelle 28) |
| `eingabe/antworten_haupt.jsonl`, `antworten_kalibrierung.jsonl`, `antworten_validierung.jsonl` | Zu bewertende Antworten je Stichprobe, zusammengestellt aus Fragenkatalog (Frage, Prüfkriterium) und `experiment_ergebnisse.jsonl` (Antwort) |
| `eingabe/referenz_kalibrierung.csv`, `referenz_validierung.csv` | *(manuell)* Menschliche Referenzkodierung für Kalibrierung und Validierung |
| `prompts/system_v1.txt`, `system_v2.txt` | Bewertungsprompt in Version v1 und v2. Eingesetzt ist v2 (Anhang IX.1) |
| `prompts/user_template_v1.txt` | Vorlage für die Nutzernachricht (Frage, Prüfkriterium, Antwort) |
| `bewertung_ausfuehren.py` | Bewertung über die OpenAI Batch-API. Befehle `check`, `prepare`, `submit`, `status`, `fetch`, `cancel`, `direkt` |
| `LIESMICH.md` | Ablauf von Kalibrierung, Validierung und Hauptlauf |
| `uebereinstimmung.py` | Übereinstimmung des Bewertungsmodells mit der menschlichen Referenz (Tabelle 28) |

### fragenkatalog/

Der Fragenkatalog selbst liegt in `rag/daten/04_fragenkatalog/fragenkatalog.json`.

| Datei / Ordner | Inhalt |
|---|---|
| `ergebnisse/abbildung_aehnlichkeit_schwelle.png` | Verteilung der Best-Match-Werte mit Ausschluss-Schwelle (Abbildung 3) |
| `ergebnisse/abbildung_fragenkatalog_kumulativ.png`, `abbildung_fragenkatalog_themen.png` | Abbildungen zur Themenauswahl (Abbildung 4) |
| `ergebnisse/aehnlichkeit_projektion.png` | 2D-Projektion (PCA) der Dokument-Embeddings beider Quellen. Das UMAP-Feld bleibt leer, weil `umap-learn` nicht installiert war |
| `ergebnisse/aehnlichkeit_verteilung.png` | Übersicht: Ähnlichkeiten innerhalb und zwischen den Quellen, Best-Match-Werte |
| `ergebnisse/aehnlichkeit_zusammenfassung.json` | Kennzahlen der Ähnlichkeiten innerhalb und zwischen den Quellen (u. a. Mittel über alle Dokumentpaare M = 0,35) |
| `ergebnisse/schwache_matches_A.csv`, `schwache_matches_B.csv` | Best-Match je Dokument in der jeweils anderen Quelle, schwächste Treffer zuerst |
| `ergebnisse/themen_uebersicht_A_B.csv` | Je Dokument aus A der ähnlichste Treffer in B, Ähnlichkeit und Eignung für den Fragenkatalog |
| `erstellung/prompts/anpassung_quellenpruefung.txt` | Prompt zur Prüfung der Quellenabdeckung (Anhang VII.3) |
| `erstellung/prompts/auswahl_vergleich.txt` | Prompt zur Auswahl je Fragenpaar (Anhang VII.2) |
| `erstellung/prompts/fragengenerierung.txt` | Prompt zur Fragengenerierung (Anhang VII.1) |
| `erstellung/prompts/referenzantworten.txt` | Prompt zu Referenzantworten und Prüfkriterien (Anhang VII.4) |
| `erstellung/fragen_aenderungen.csv` | Je Frage Herkunft, Kandidat, Frage nach der Auswahl, Endfassung und Art der Änderung (17 unverändert, 49 angepasst) |
| `erstellung/fragenkatalog_arbeitsblatt.xlsx` | *(manuell)* 132 Kandidatenfragen beider Modelle mit Kriterienbewertung, ausgewählte Frage, Referenzantwort und Prüfkriterium. Blatt „Prüfung“ mit Befund und Vorschlag je Frage (11.10.2026) |
| `erstellung/LIESMICH.md` | Ablauf der Fragenerstellung |
| `referenztests/ANLEITUNG.txt` | Anleitung zum Testlauf mit Docker |
| `referenztests/ergebnis.txt` | Protokoll der Prüfung der Referenzantworten gegen PostgreSQL 18.6 |
| `referenztests/referenzantworten_pruefen.sh` | Testskript für alle 66 Referenzantworten |
| `abbildung_aehnlichkeit_schwelle.py` | Erzeugt Abbildung 3 |
| `abbildungen_themenabdeckung.py` | Erzeugt Abbildung 4 und die Werte für Tabelle 23 |
| `themenaehnlichkeit.py` | Themenähnlichkeit von A und B (Cosine Similarity auf Dokumentebene, Best-Match je Dokument) |

### parsons/

| Datei / Ordner | Inhalt |
|---|---|
| `eingabe/kalibrierungsstichprobe_B.json` | Die 10 Threads aus Quelle B, an denen der Prompt der LLM-Kodierung (Abschnitt 4.3.2) geschärft wurde. Enthält nur die Threads, nicht die Handkodierung. Für Quelle A waren es laut Validierungsblatt die ersten 10 der 431 Dateien |
| `eingabe/validierung_llm_kodierung.csv` | *(manuell)* Validierung der LLM-Kodierung: 20 zufällig gezogene Einheiten je Quelle (ohne die Kalibrierungseinheiten), blind von Hand kodiert und den LLM-Werten gegenübergestellt. Exakte Übereinstimmung Erstellungskontext 85 %, Kontextabhängigkeit 92,5 % (37 von 40 Einheiten haben in beiden Kodierungen den Wert 2) |
| `ergebnisse/autorenschaft_B.csv` | Autorenschaft je Thread mit Begründung (320 von 3.123 Threads mit Wert 0) |
| `ergebnisse/erstellungskontext_A.csv`, `erstellungskontext_B.csv` | LLM-Kodierung des Erstellungskontexts je Dokument mit Begründung |
| `ergebnisse/format_maschinenlesbarkeit_A.csv`, `format_maschinenlesbarkeit_B.csv` | Format-Maschinenlesbarkeit je Dokument mit Begründung |
| `ergebnisse/granularitaet_A.csv`, `granularitaet_B.csv` | Granularität je Dokument mit Länge, Zahl der Gliederungselemente und Begründung |
| `ergebnisse/indikatoren_gesamt_vs_abgerufen.csv` | Indikatoren des Gesamtkorpus im Vergleich zu den abgerufenen Chunks (Tabelle 14) |
| `ergebnisse/indikatoren_je_dokument.csv` | Alle Indikatoren je Dokument zusammengeführt (Grundlage Tabelle 4) |
| `ergebnisse/indikatoren_je_frage.csv` | Mittelwert der Indikatoren über die abgerufenen Chunks je Frage und Quelle |
| `ergebnisse/kontextabhaengigkeit_A.csv`, `kontextabhaengigkeit_B.csv` | LLM-Kodierung der Kontextabhängigkeit je Dokument mit Begründung |
| `ergebnisse/korrelationen.csv` | Spearman-Korrelationen zwischen Indikatoren und Antwortqualität (Tabelle 15) |
| `ergebnisse/schemabindung_A.csv` | Schemabindung je Datei mit Textanteil in Strukturelementen und Begründung |
| `prompts/erstellungskontext.txt`, `kontextabhaengigkeit.txt` | Prompts der LLM-Kodierung (Anhang V) |
| `autorenschaft_B.py` | Autorenschaft für Quelle B über die Anzeigenamen in `metadaten.csv`. 0, wenn der Name von Frage oder Antwort dem Muster `user` mit angehängter Zahl entspricht (Platzhalter für gelöschte Konten, aber auch Standardname neuer Konten), sonst 1. Der Kontostatus wurde nicht über die API abgefragt |
| `format_maschinenlesbarkeit_A.py`, `format_maschinenlesbarkeit_B.py` | Format-Maschinenlesbarkeit je Quelle |
| `granularitaet_A.py`, `granularitaet_B.py` | Granularität je Quelle (Schwelle 5.000 Zeichen) |
| `indikatoren_je_frage.py` | Mittelt die Indikatoren der abgerufenen Chunks je Frage (Tabelle 14) |
| `indikatoren_zusammenfuehren.py` | Führt die Indikatoren je Dokument zusammen |
| `korrelationen.py` | Spearman-Korrelationen je Quelle zwischen Indikatoren und Antwortqualität (Tabelle 15) |
| `llm_kodierung_A.py`, `llm_kodierung_B.py` | LLM-Kodierung von Erstellungskontext und Kontextabhängigkeit mit Qwen3.5:9b (Prompt über `PROMPT_FILE` wählen) |
| `schemabindung_A.py` | Schemabindung für Quelle A |

Welches Skript welchen Indikator erhebt:

| Indikator | Quelle A | Quelle B |
|---|---|---|
| Format-Maschinenlesbarkeit | `format_maschinenlesbarkeit_A.py` | `format_maschinenlesbarkeit_B.py` |
| Granularität | `granularitaet_A.py` | `granularitaet_B.py` |
| Schemabindung | `schemabindung_A.py` | konstant 1, kein Skript |
| Autorenschaft | konstant 2, kein Skript | `autorenschaft_B.py` |
| Erstellungskontext, Kontextabhängigkeit | `llm_kodierung_A.py` | `llm_kodierung_B.py` |

Auffindbarkeit, Zugriffsbeschränkung, rechtlicher Rahmen, Versionierung und Dokumentation sind für beide Quellen Korpuskonstanten (Abschnitt 4.3.1) und werden nicht per Skript erhoben.

### rag/

| Datei / Ordner | Inhalt |
|---|---|
| `daten/00_rohdaten/quelle_A/quelle_A_docs/`, `quelle_A_docs_func/`, `quelle_A_docs_ref/` | 431 SGML-Dateien aus `doc/src/sgml` von github.com/postgres/postgres, Commit `78758d3` (21.07.2026): Kapitel, Funktionsreferenz, Befehlsreferenz |
| `daten/00_rohdaten/quelle_A/git_metadaten_kapitel.csv`, `git_metadaten_referenzen.csv` | Git-Metadaten je Datei (letzte Änderung, Autor, Commit), gehen in das einheitliche Schema ein |
| `daten/00_rohdaten/quelle_A/kategorisierung.csv` | Liste aller 431 Dateien von Quelle A mit Ordner und Kategorie (thematisches Kapitel, Befehls- oder Funktionsreferenz). Eingabe für `vereinheitlichung.py` und `llm_kodierung_A.py` |
| `daten/00_rohdaten/quelle_B/erhebung/` | Rohdaten der Teilabfragen vor dem Zusammenführen (`teilabfragen/`) und die 417 Top-Fragen mit akzeptierter Antwort (`top_voted_417.json`, `top_voted_417_metadaten.csv`) |
| `daten/00_rohdaten/quelle_B/korpus.json` | 3.123 Stack-Overflow-Threads mit Tag `postgresql` (Frage und akzeptierte Antwort), am 23.07.2026 über die Stack Exchange API abgerufen (JavaScript im Browser, ausgeführt mit Claude in Chrome). Geschichtete Stichprobe: Top-500 nach Score (davon 417 mit akzeptierter Antwort), je Top-100 zu 30 Themen-Tags und je Jahrgang 2008–2026, dedupliziert nach Frage-ID |
| `daten/00_rohdaten/quelle_B/metadaten.csv` | Metadaten der Threads (Autoren, Score, Lizenz, URL), Grundlage der Autorenschaft |
| `daten/00_rohdaten/quelle_B/statistik.txt` | Umfang und Zusammensetzung von Quelle B |
| `daten/00_rohdaten/LIZENZEN.md` | Lizenzen beider Quellen |
| `daten/01_vereinheitlicht/` | `quelle_A.json`, `quelle_B.json`: beide Quellen im einheitlichen Schema (431 bzw. 3.123 Dokumente). Das Feld `sample_source` in `quelle_B.json` gibt an, über welche Teilabfrage ein Thread erhoben wurde (`top_voted_417` oder `topic_<Tag>`) |
| `daten/02_chunks/` | `quelle_A.json`, `quelle_B.json`: Chunks mit höchstens 512 Tokens samt Metadaten. Die beiden `allfiles.sgml` (Funktions- und Befehlsreferenz) enthalten keinen Text und ergeben keine Chunks, daher umfasst Quelle A ab hier 429 Dokumente |
| `daten/03_embeddings/` | `quelle_a.npy`, `quelle_b.npy`: Embedding-Matrizen. `quelle_a_ids.json`, `quelle_b_ids.json`: Chunk-IDs in Zeilenreihenfolge. `quelle_a_meta.json`, `quelle_b_meta.json`: Metadaten je Chunk |
| `daten/04_fragenkatalog/` | `fragenkatalog.json`: die 66 Fragen mit ID, Themenkategorie, Rang und Fragetyp (Abschnitt 4.6). Referenzantworten und Prüfkriterien stehen in Anhang VIII und in `bewertung/eingabe/antworten_*.jsonl` |
| `daten/05_experiment/` | `experiment_ergebnisse.jsonl`: 990 Antworten (Frage, Bedingung, Lauf, Seed, Antwort, abgerufene Chunks). `experiment_ergebnisse_meta.json`: Einstellungen des Laufs. `retrieval_log.jsonl`: abgerufene Chunks und Scores je Frage und Quelle. `vortest_presence_penalty.md`: Ergebnis des Vortests |
| `skripte/chunking.py` | Zerlegt die Dokumente in Chunks von höchstens 512 Tokens ohne Overlap |
| `skripte/embedding.py` | Erzeugt die Embeddings mit Qwen3-Embedding-0.6B |
| `skripte/erhebung_quelle_b.py` | Erhebung von Quelle B über die Stack Exchange API, nachträglich als Skript formuliert (Original lief als JavaScript im Browser). Schreibt in einen eigenen Ausgabeordner |
| `skripte/experiment.py` | Führt alle Fragen unter A, B und C aus |
| `skripte/generierung.py` | Antwortgenerierung über Ollama. Die Prompts aus Anhang VI stehen in `konfiguration.yaml` (`system_prompt`, `system_prompt_no_context`) |
| `skripte/konfiguration.py` | Lädt `konfiguration.yaml` |
| `skripte/retrieval.py` | FAISS-Index je Quelle, Ähnlichkeitssuche mit k = 5 |
| `skripte/vereinheitlichung.py` | Überführt beide Quellen in ein einheitliches Schema, löst Querverweise in A auf |
| `skripte/vortest_presence_penalty.py` | Vortest, ob `presence_penalty` 1,5 statt 0,0 den SQL-Code in den Antworten verändert |
| `konfiguration.yaml` | Pfade, Modelle und Parameter der Pipeline |

## Hinweis

Alle Ausgaben der Sprachmodelle aus Experiment und Bewertung liegen bei, damit sich die Auswertung ohne neue Modell- oder API-Aufrufe nachvollziehen lässt.
