"""Bewertung der Antworten durch das Bewertungsmodell über die OpenAI Batch-API (benötigt OPENAI_API_KEY).

Aufruf: python bewertung_ausfuehren.py check | prepare|submit|status|fetch|cancel|direkt <stichprobe> [lauf2]
Eingabe: eingabe/antworten_<stichprobe>.jsonl, Ausgabe: ausgabe/urteile_<stichprobe>_<PROMPT_VERSION>.jsonl"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

# ---------------------------------------------------------------- Einstellungen
MODEL = "gpt-6.1-sol"          # Modell-ID mit `python bewertung_ausfuehren.py check` prüfen
REASONING_EFFORT = "medium"
MAX_OUTPUT_TOKENS = 16000      # Obergrenze inkl. Reasoning-Tokens, verhindert Kostenausreißer
PROMPT_VERSION = "v2"
USE_JSON_SCHEMA = True         # Structured Outputs; bei Fehlermeldung zum Schema auf False setzen

# Batch-Preise in USD pro 1 Mio. Tokens (Stand 25.10.2026, laut OpenAI-Preisseite)
PRICE_INPUT = 1.00
PRICE_CACHED = 0.05
PRICE_OUTPUT = 5.00

HERE = Path(__file__).parent
LAUF = ""  # optionale Laufkennung als drittes Argument, z. B. "lauf2"
SYSTEM_PROMPT = (HERE / "prompts" / f"system_{PROMPT_VERSION}.txt").read_text(encoding="utf-8")
# Nutzernachricht: eigene Version, falls vorhanden, sonst unverändert die aus v1
_ut = HERE / "prompts" / f"user_template_{PROMPT_VERSION}.txt"
USER_TEMPLATE = (_ut if _ut.exists() else HERE / "prompts" / "user_template_v1.txt").read_text(encoding="utf-8")

SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["abstention", "correctness", "false_statement", "alternative"],
    "properties": {
        "abstention": {"type": "boolean"},
        "correctness": {
            "type": "object", "additionalProperties": False,
            "required": ["score", "reason"],
            "properties": {"score": {"type": "integer", "enum": [0, 1, 2]},
                           "reason": {"type": "string"}},
        },
        "false_statement": {
            "type": "object", "additionalProperties": False,
            "required": ["score", "statements", "reason"],
            "properties": {
                "score": {"type": "integer", "enum": [0, 1]},
                "statements": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False,
                    "required": ["quote", "why"],
                    "properties": {"quote": {"type": "string"}, "why": {"type": "string"}}}},
                "reason": {"type": "string"},
            },
        },
        "alternative": {
            "type": "object", "additionalProperties": False,
            "required": ["flag", "description"],
            "properties": {"flag": {"type": "boolean"}, "description": {"type": "string"}},
        },
    },
}


def client():
    from openai import OpenAI
    return OpenAI()


def user_message(item):
    # str.replace statt format(), weil Antworten geschweifte Klammern enthalten
    msg = USER_TEMPLATE
    for key in ["question", "core", "required", "optional_equivalent", "answer"]:
        val = (item.get(key) or "").strip() or "--"
        msg = msg.replace("{" + key + "}", val)
    return msg


def request_body(item):
    body = {
        "model": MODEL,
        "reasoning": {"effort": REASONING_EFFORT},
        "instructions": SYSTEM_PROMPT,
        "input": user_message(item),
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "store": False,
    }
    if USE_JSON_SCHEMA:
        body["text"] = {"format": {"type": "json_schema", "name": "judge_result",
                                   "schema": SCHEMA, "strict": True}}
    return body


def paths(name):
    # Eingabe je Stichprobe, alle Ausgaben je Stichprobe UND Prompt-Version (z. B. kalibrierung_v1)
    run = f"{name}_{PROMPT_VERSION}" + (f"_{LAUF}" if LAUF else "")
    p = {k: HERE / "ausgabe" / v.format(run) for k, v in {
        "batch": "batch/batch_{}.jsonl", "state": "batch/batch_{}_state.json", "raw": "batch/batch_{}_raw.jsonl",
        "out": "urteile_{}.jsonl", "err": "urteile_{}_fehler.jsonl"}.items()}
    for pfad in p.values():
        pfad.parent.mkdir(parents=True, exist_ok=True)
    p["input"] = HERE / "eingabe" / f"antworten_{name}.jsonl"
    return p


def load_state(p):
    return json.loads(p["state"].read_text()) if p["state"].exists() else {}


def save_state(p, state):
    p["state"].write_text(json.dumps(state, indent=2, ensure_ascii=False))


# ---------------------------------------------------------------- Befehle
def cmd_check():
    c = client()
    try:
        m = c.models.retrieve(MODEL)
        print(f"OK: Modell '{m.id}' verfügbar (owned_by={m.owned_by}).")
    except Exception as e:
        print(f"Modell '{MODEL}' nicht gefunden: {e}")
        print("Verfügbare Modelle mit 'sol' oder 'gpt-6' im Namen:")
        for m in c.models.list():
            if "sol" in m.id or "gpt-6" in m.id:
                print("  ", m.id)


def cmd_prepare(name):
    p = paths(name)
    items = [json.loads(l) for l in p["input"].read_text(encoding="utf-8").splitlines() if l.strip()]
    ids = [i["id"] for i in items]
    assert len(ids) == len(set(ids)), "IDs sind nicht eindeutig"
    with p["batch"].open("w", encoding="utf-8") as fh:
        for it in items:
            fh.write(json.dumps({"custom_id": it["id"], "method": "POST", "url": "/v1/responses",
                                 "body": request_body(it)}, ensure_ascii=False) + "\n")
    chars = sum(len(SYSTEM_PROMPT) + len(user_message(i)) for i in items)
    est_in = chars / 4
    print(f"{len(items)} Anfragen in {p['batch'].name} geschrieben.")
    print(f"Grobe Schätzung Input: ~{est_in/1e6:.3f} Mio. Tokens (~{est_in/1e6*PRICE_INPUT:.2f} $). "
          f"Output hängt vom Reasoning ab; nach dem ersten Lauf zeigt 'fetch' die echten Kosten.")
    print("Zum Prüfen vor dem Absenden: erste Zeile ansehen, z. B. mit  head -c 3000", p["batch"].name)


def cmd_submit(name):
    p = paths(name)
    state = load_state(p)
    if state.get("batch_id"):
        sys.exit(f"Für '{name}' mit Prompt {PROMPT_VERSION} existiert schon Batch {state['batch_id']}. "
                 f"Für eine neue Runde PROMPT_VERSION erhöhen und prompts/system_<version>.txt anlegen.")
    c = client()
    f = c.files.create(file=p["batch"].open("rb"), purpose="batch")
    b = c.batches.create(input_file_id=f.id, endpoint="/v1/responses", completion_window="24h",
                         metadata={"stichprobe": name, "prompt": PROMPT_VERSION})
    state = {"stichprobe": name, "batch_id": b.id, "input_file_id": f.id, "model": MODEL,
             "reasoning_effort": REASONING_EFFORT, "prompt_version": PROMPT_VERSION,
             "submitted_at": datetime.now(timezone.utc).isoformat()}
    save_state(p, state)
    print(f"Batch {b.id} gestartet (Status: {b.status}). Mit 'status {name}' abfragen.")


def cmd_status(name):
    p = paths(name)
    state = load_state(p)
    b = client().batches.retrieve(state["batch_id"])
    rc = b.request_counts
    print(f"Status: {b.status} · erledigt {rc.completed} · fehlgeschlagen {rc.failed} · gesamt {rc.total}")
    if b.status in ("failed", "expired", "cancelled") and b.errors:
        for e in b.errors.data:
            print("  Fehler:", e.code, e.message)
    return b


def cmd_cancel(name):
    p = paths(name)
    state = load_state(p)
    b = client().batches.cancel(state["batch_id"])
    print(f"Batch {b.id}: {b.status}. Bereits erledigte Anfragen werden abgerechnet, der Rest nicht.")
    state["cancelled_at"] = datetime.now(timezone.utc).isoformat()
    target = p["state"].with_name(p["state"].name.replace("_state", "_abgebrochen_state"))
    target.write_text(json.dumps(state, indent=2, ensure_ascii=False))
    p["state"].unlink()


def extract_text(body):
    if body.get("output_text"):
        return body["output_text"]
    parts = []
    for item in body.get("output", []):
        if item.get("type") == "message":
            for c in item.get("content", []):
                if c.get("type") == "output_text":
                    parts.append(c.get("text", ""))
    return "".join(parts)


def cmd_fetch(name):
    p = paths(name)
    state = load_state(p)
    c = client()
    b = c.batches.retrieve(state["batch_id"])
    if b.status != "completed":
        sys.exit(f"Batch noch nicht fertig (Status: {b.status}).")
    raw = c.files.content(b.output_file_id).text
    if b.error_file_id:
        raw += c.files.content(b.error_file_id).text
    p["raw"].write_text(raw, encoding="utf-8")
    parse_raw(name, raw, state)
    state["completed_at"] = datetime.fromtimestamp(b.completed_at, timezone.utc).isoformat() if b.completed_at else None
    save_state(p, state)


def cmd_direkt(name):
    """Dieselben Anfragen wie im Batch, aber sofort (doppelter Preis)."""
    p = paths(name)
    p["state"] = p["state"].with_name(p["state"].name.replace("_state", "_direkt_state"))
    p["raw"] = p["raw"].with_name(p["raw"].name.replace("_raw", "_direkt_raw"))
    items = [json.loads(l) for l in p["input"].read_text(encoding="utf-8").splitlines() if l.strip()]
    done = set()
    if p["raw"].exists():  # Fortsetzen nach Abbruch
        done = {json.loads(l)["custom_id"] for l in p["raw"].read_text(encoding="utf-8").splitlines() if l.strip()}
    c = client()
    state = {"stichprobe": name, "modus": "direkt", "model": MODEL, "reasoning_effort": REASONING_EFFORT,
             "prompt_version": PROMPT_VERSION, "started_at": datetime.now(timezone.utc).isoformat()}
    with p["raw"].open("a", encoding="utf-8") as fh:
        for n, it in enumerate(items, 1):
            if it["id"] in done:
                continue
            for attempt in range(3):
                try:
                    r = c.responses.create(**request_body(it))
                    line = {"custom_id": it["id"], "response": {"status_code": 200, "body": r.model_dump()}, "error": None}
                    break
                except Exception as e:
                    line = {"custom_id": it["id"], "response": None, "error": str(e)}
                    time.sleep(5 * (attempt + 1))
            fh.write(json.dumps(line, ensure_ascii=False) + "\n"); fh.flush()
            print(f"  {n}/{len(items)} {it['id']} {'ok' if line['error'] is None else 'FEHLER: ' + line['error'][:80]}")
    state["completed_at"] = datetime.now(timezone.utc).isoformat()
    global PRICE_INPUT, PRICE_CACHED, PRICE_OUTPUT
    PRICE_INPUT, PRICE_CACHED, PRICE_OUTPUT = PRICE_INPUT * 2, PRICE_CACHED * 2, PRICE_OUTPUT * 2  # kein Batch-Rabatt
    parse_raw(name, p["raw"].read_text(encoding="utf-8"), state, state_path=p["state"])
    print("Hinweis: Kosten oben zum Direktpreis. Im Batch kostet derselbe Lauf die Hälfte.")


def parse_raw(name, raw, state=None, state_path=None):
    p = paths(name)
    ok, bad = [], []
    tok = {"in": 0, "cached": 0, "out": 0, "reasoning": 0}
    models = set()
    for line in raw.splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        cid = d.get("custom_id")
        resp = d.get("response") or {}
        body = resp.get("body") or {}
        if d.get("error") or resp.get("status_code") != 200:
            bad.append({"id": cid, "fehler": d.get("error") or body.get("error")}); continue
        u = body.get("usage") or {}
        tok["in"] += u.get("input_tokens", 0)
        tok["cached"] += (u.get("input_tokens_details") or {}).get("cached_tokens", 0)
        tok["out"] += u.get("output_tokens", 0)
        tok["reasoning"] += (u.get("output_tokens_details") or {}).get("reasoning_tokens", 0)
        models.add(body.get("model"))
        if body.get("status") not in (None, "completed"):
            bad.append({"id": cid, "fehler": f"Antwortstatus {body.get('status')}",
                        "details": body.get("incomplete_details")}); continue
        try:
            res = json.loads(extract_text(body))
            assert res["correctness"]["score"] in (0, 1, 2) and res["false_statement"]["score"] in (0, 1)
        except Exception as e:
            bad.append({"id": cid, "fehler": f"Ausgabe nicht lesbar: {e}", "text": extract_text(body)[:500]}); continue
        ok.append({"id": cid, **res, "_model": body.get("model"),
                   "_usage": {"input": u.get("input_tokens"), "output": u.get("output_tokens")}})
    order = {json.loads(l)["id"]: i for i, l in enumerate(p["input"].read_text(encoding="utf-8").splitlines()) if l.strip()}
    ok.sort(key=lambda r: order.get(r["id"], 1e9))
    with p["out"].open("w", encoding="utf-8") as fh:
        for r in ok:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    if bad:
        with p["err"].open("w", encoding="utf-8") as fh:
            for r in bad:
                fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    n = len(ok) + len(bad)
    cost = ((tok["in"] - tok["cached"]) * PRICE_INPUT + tok["cached"] * PRICE_CACHED + tok["out"] * PRICE_OUTPUT) / 1e6
    print(f"{len(ok)} gültige Urteile, {len(bad)} ohne gültiges Ergebnis"
          + (f" (siehe {p['err'].name})" if bad else "") + f" → {p['out'].name}")
    print(f"Modellversion(en) laut API: {', '.join(sorted(m for m in models if m))}")
    if n:
        print(f"Tokens: Input {tok['in']:,} (davon cached {tok['cached']:,}), Output {tok['out']:,} "
              f"(davon Reasoning {tok['reasoning']:,})")
        print(f"Kosten dieses Laufs: ~{cost:.2f} $ · pro Antwort ~{cost/n:.4f} $ · "
              f"hochgerechnet auf 990 Antworten ~{cost/n*990:.2f} $")
    if state is not None:
        state.update({"n_ok": len(ok), "n_fehler": len(bad), "tokens": tok, "kosten_usd": round(cost, 4),
                      "modellversionen": sorted(m for m in models if m)})
        if state_path:
            state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False))
        else:
            save_state(p, state)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    LAUF = args[1] if len(args) > 1 else ""   # optional, z. B. "lauf2" für die Wiederholung der Validierung
    if cmd == "check":
        cmd_check()
    elif cmd in ("prepare", "submit", "status", "fetch", "direkt", "cancel") and args:
        {"prepare": cmd_prepare, "submit": cmd_submit, "status": cmd_status, "fetch": cmd_fetch,
         "direkt": cmd_direkt, "cancel": cmd_cancel}[cmd](args[0])
    else:
        sys.exit(__doc__)