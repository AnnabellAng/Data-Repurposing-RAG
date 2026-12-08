"""Erhebung von Quelle B: geschichtete Stichprobe von Stack-Overflow-Threads mit Tag "postgresql" (Abschnitt 4.2.2).

Nachträglich als Python-Skript formulierte Fassung. Die Original-Erhebung (23.07.2026) lief mit denselben
API-Abfragen als JavaScript im Browser; ihre Rohdaten liegen in rag/daten/00_rohdaten/quelle_B/erhebung/.
Ein neuer Lauf liefert wegen geänderter Scores und gelöschter Beiträge keinen identischen Korpus.
Aufruf: python rag/skripte/erhebung_quelle_b.py [--key API_KEY] [--out ordner]   (benötigt requests; ohne Key ca. 300 Requests/Tag)
"""

import argparse
import csv
import datetime as dt
import json
import time
from collections import Counter
from pathlib import Path

import requests

API = "https://api.stackexchange.com/2.3"
SITE = "stackoverflow"
BASE_TAG = "postgresql"

# Themen-Tags (aus Quelle A abgeleitet). "citext" lieferte keine Treffer und fehlt,
# "materialized-view" wurde durch "materialized-views" ersetzt.
TOPIC_TAGS = [
    "jsonb", "full-text-search", "window-functions", "plpgsql", "triggers",
    "indexing", "postgresql-performance", "replication", "partitioning",
    "foreign-data-wrapper", "row-level-security", "backup", "vacuum",
    "common-table-expression", "sequence", "arrays", "date", "docker",
    "locking", "schema", "postgresql-copy", "upsert", "constraints",
    "connection-pooling", "libpq", "pg-dump", "hstore", "stored-procedures",
    "information-schema", "materialized-views",
]

YEARS = range(2008, 2027)           # Zeit-Stratum
TOP_SCORE_PAGES = 5                 # Score-Stratum: 5 x 100 = Top-500
PER_STRATUM_PAGES = 1               # Themen-/Zeit-Stratum: Top-100 je Block


class SEClient:
    """Minimaler Client mit Quota- und Backoff-Behandlung."""

    def __init__(self, key=None):
        self.key = key
        self.session = requests.Session()
        self.requests_made = 0
        self.quota_remaining = None

    def get(self, path, **params):
        params.setdefault("site", SITE)
        if self.key:
            params["key"] = self.key
        r = self.session.get(f"{API}{path}", params=params, timeout=30)
        self.requests_made += 1
        data = r.json()
        if "error_id" in data:
            raise RuntimeError(f"API-Fehler {data['error_id']}: {data.get('error_message')}")
        self.quota_remaining = data.get("quota_remaining")
        # Die API verlangt Pausen, wenn sie ein "backoff"-Feld schickt.
        if data.get("backoff"):
            time.sleep(int(data["backoff"]) + 1)
        else:
            time.sleep(0.2)
        return data


def fetch_questions(client, pages, **filters):
    """Fragen nach Score sortiert, inkl. Fragetext (filter=withbody)."""
    items = []
    for page in range(1, pages + 1):
        data = client.get(
            "/questions", order="desc", sort="votes", filter="withbody",
            pagesize=100, page=page, **filters,
        )
        items.extend(data["items"])
        if not data.get("has_more"):
            break
    # Nur Fragen mit akzeptierter Antwort sind für den Korpus verwendbar.
    return [q for q in items if q.get("accepted_answer_id")]


def fetch_answers(client, answer_ids):
    """Akzeptierte Antworten in Batches zu je 100 IDs nachladen.
    Wichtig: pagesize=100 setzen, sonst liefert die API nur 30 pro Batch."""
    answers = {}
    ids = list(answer_ids)
    for i in range(0, len(ids), 100):
        batch = ids[i:i + 100]
        data = client.get(
            "/answers/" + ";".join(map(str, batch)),
            filter="withbody", pagesize=100,
        )
        for a in data["items"]:
            answers[a["answer_id"]] = a
    return answers


def unix(year, month, day):
    return int(dt.datetime(year, month, day, tzinfo=dt.timezone.utc).timestamp())


def to_record(q, a, source):
    def day(ts):
        return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d") if ts else None
    return {
        "id": q["question_id"],
        "title": q["title"],
        "body": q.get("body"),
        "tags": q.get("tags"),
        "score": q.get("score"),
        "views": q.get("view_count"),
        "created": day(q.get("creation_date")),
        "author": (q.get("owner") or {}).get("display_name"),
        "url": q["link"].split("?")[0],
        "license": q.get("content_license"),
        "answer_id": q["accepted_answer_id"],
        "answer_body": a.get("body") if a else None,
        "answer_score": a.get("score") if a else None,
        "answer_created": day(a.get("creation_date")) if a else None,
        "answer_author": (a.get("owner") or {}).get("display_name") if a else None,
        "sample_source": source,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--key", help="optionaler Stack-Apps-API-Key")
    ap.add_argument("--out", default="quelle_B_output")
    args = ap.parse_args()

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    client = SEClient(args.key)

    # Reihenfolge = Priorität bei Duplikaten: Ein Thread behält die erste Herkunft.
    strata = []  # Liste aus (sample_source, [fragen])

    print("1/3 Score-Stratum ...")
    strata.append(("top_voted", fetch_questions(client, TOP_SCORE_PAGES, tagged=BASE_TAG)))

    print("2/3 Themen-Stratum ...")
    for tag in TOPIC_TAGS:
        qs = fetch_questions(client, PER_STRATUM_PAGES, tagged=f"{BASE_TAG};{tag}")
        print(f"   {tag:28s} {len(qs):4d}")
        strata.append((f"topic_{tag}", qs))

    print("3/3 Zeit-Stratum ...")
    for year in YEARS:
        qs = fetch_questions(
            client, PER_STRATUM_PAGES, tagged=BASE_TAG,
            fromdate=unix(year, 1, 1), todate=unix(year + 1, 1, 1) - 1,
        )
        print(f"   {year} {len(qs):4d}")
        strata.append((f"time_{year}", qs))

    # Deduplizieren nach Frage-ID
    seen, ordered = {}, []
    for source, qs in strata:
        for q in qs:
            if q["question_id"] not in seen:
                seen[q["question_id"]] = (q, source)
                ordered.append(q["question_id"])

    print(f"Antworten nachladen für {len(ordered)} eindeutige Fragen ...")
    answers = fetch_answers(client, [seen[i][0]["accepted_answer_id"] for i in ordered])

    records = [
        to_record(q, answers.get(q["accepted_answer_id"]), src)
        for q, src in (seen[i] for i in ordered)
    ]
    # Threads ohne abrufbare Antwort (z. B. gelöscht) verwerfen
    records = [r for r in records if r["answer_body"] and r["body"] and r["title"]]

    # --- Ausgabe ---
    with open(out / "korpus.json", "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=1)

    cols = ["question_id", "titel", "erstellt_am", "autor_frage", "score", "views",
            "answer_id", "antwort_erstellt_am", "autor_antwort", "answer_score",
            "lizenz", "url", "sample_source"]
    with open(out / "metadaten.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in records:
            w.writerow([r["id"], r["title"], r["created"], r["author"], r["score"], r["views"],
                        r["answer_id"], r["answer_created"], r["answer_author"],
                        r["answer_score"], r["license"], r["url"], r["sample_source"]])

    chars = sum(len(r["body"]) + len(r["answer_body"]) for r in records)
    counts = Counter(r["sample_source"] for r in records)
    with open(out / "statistik.txt", "w", encoding="utf-8") as f:
        f.write(f"Erhebungszeitpunkt (UTC): {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M}\n")
        f.write(f"Eindeutige Threads: {len(records)}\n")
        f.write(f"Zeichen body+answer_body: {chars}\n")
        f.write(f"API-Requests: {client.requests_made}, Rest-Quota: {client.quota_remaining}\n\n")
        for src, n in counts.most_common():
            f.write(f"  {src}: {n}\n")

    print(f"Fertig: {len(records)} Threads, {chars:,} Zeichen -> {out.resolve()}")


if __name__ == "__main__":
    main()
