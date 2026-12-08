# Erstellung des Fragenkatalogs (Abschnitt 4.6.4)

1. Fragengenerierung: `prompts/fragengenerierung.txt` (Anhang VII.1) an Claude Opus 5 und Gemini 3.8 Flash, je Themenkategorie ein neuer Chat. Ergebnis: 132 Kandidatenfragen, zwei je Thema und Fragetyp.
2. Auswahl: Je Thema und Fragetyp wird eine der beiden Fragen ausgewählt, zunächst manuell (Kriterienpunkte im Arbeitsblatt), dann durch GPT-6.1 Sol (Reasoning medium) mit `prompts/auswahl_vergleich.txt`. In diesem Schritt stehen keine Datenquellen zur Verfügung.
3. Prüfung der ausgewählten Fragen durch ChatGPT (11.10.2026, Blatt „Prüfung“): Status je Frage (Ändern, Präzisieren, Unauffällig), Befund, Vorschlag und Beleg in der Dokumentation von PostgreSQL 18.
4. Quellenprüfung: GPT-6.1 Sol erhält beide Datensätze und prüft mit `prompts/anpassung_quellenpruefung.txt`, ob jede ausgewählte Frage vollständig aus Quelle A und B beantwortbar ist. Bei Lücken wird die Frage minimal angepasst und erneut geprüft.
5. Endfassung: `rag/daten/04_fragenkatalog/fragenkatalog.json` (66 Fragen).
6. Referenzantworten und Prüfkriterien (Abschnitt 4.6.5): GPT-6.1 Sol mit `prompts/referenzantworten.txt` (Anhang VII.4). Die Prüfung gegen PostgreSQL 18.6 liegt in `../referenztests/`.

| Datei | Inhalt |
|---|---|
| `fragenkatalog_arbeitsblatt.xlsx` | *(manuell)* Blatt „Fragenkatalog“: Kandidatenfragen beider Modelle, Kriterienbewertung je Kandidat (0/1), ausgewählte Frage, Herkunft, Referenzantwort und Prüfkriterium. Blatt „Prüfung“: Prüfung der 66 Fragen vom 11.10.2026 mit Status (Ändern, Präzisieren, Unauffällig), Befund, Vorschlag und Beleg in der Dokumentation |
| `fragen_aenderungen.csv` | Je Frage Herkunft (Claude, Gemini, Manuell), Kandidat des Modells, Frage nach der Auswahl, Endfassung, Art der Änderung sowie Status und Befund aus der Prüfung vom 11.10.2026. Abgeleitet aus Arbeitsblatt und `fragenkatalog.json`: 17 unverändert, 49 angepasst (3 davon schon bei der Auswahl, 46 bei der Quellenprüfung) |

Die Prompts entsprechen Anhang VII.1 bis VII.4 der Arbeit.
