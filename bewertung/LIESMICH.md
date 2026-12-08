# Bewertung der Antworten (OpenAI Batch-API)

1. `pip install openai` und `OPENAI_API_KEY` setzen (Ausgabenlimit im OpenAI-Konto, z. B. 25 $).
2. `python bewertung_ausfuehren.py check`: prüft, ob die Modell-ID stimmt. Falls nicht, korrekte ID in `MODEL` eintragen.
3. Kalibrierung:
   - `python bewertung_ausfuehren.py prepare kalibrierung`
   - `python bewertung_ausfuehren.py submit kalibrierung`
   - `python bewertung_ausfuehren.py status kalibrierung`, wiederholen bis `completed` (meist Minuten bis wenige Stunden, max. 24 h)
   - `python bewertung_ausfuehren.py fetch kalibrierung`: zeigt echte Kosten und Hochrechnung auf 990 Antworten
   - `python uebereinstimmung.py ausgabe/urteile_kalibrierung_v1.jsonl eingabe/referenz_kalibrierung.csv`
4. Abweichungen besprechen, Prompt als `prompts/system_v2.txt` speichern, `PROMPT_VERSION = "v2"` setzen, Kalibrierung wiederholen.
5. Prompt einfrieren, dann `validierung` genauso (zweimal laufen lassen für die Wiederholungsübereinstimmung, zweiter Lauf mit `lauf2` als drittem Argument).
6. Hauptlauf: `haupt`.

Ordner: `eingabe/` (zu bewertende Antworten, menschliche Referenzkodierung), `ausgabe/` (Urteile je Stichprobe und Prompt-Version), `ausgabe/batch/` (Batch-Anfragen, Rohantworten und Status der OpenAI-API).
