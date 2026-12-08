"""Führt die Parsons-Indikatordateien zu einer Datei je Dokument zusammen.

Aufruf: python indikatoren_zusammenfuehren.py [retrieval_log.jsonl]   (Standard: rag/daten/05_experiment/)
Ausgabe: ergebnisse/indikatoren_je_dokument.csv"""
import csv, json, os, sys, collections as C

csv.field_size_limit(10**9)
HIER = os.path.dirname(os.path.abspath(__file__))
ERG = os.path.join(HIER, "ergebnisse")
LOG = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HIER, "..", "rag", "daten", "05_experiment", "retrieval_log.jsonl")


def load(f):
    return list(csv.DictReader(open(os.path.join(ERG, f), encoding='utf-8-sig')))


def sc(x):
    return float(x) if str(x).strip() != '' else None


# A: Schlüssel = relativer_pfad (quelle_A_docs[/_func|_ref]/datei.sgml)
A = C.defaultdict(dict)
for f, k in [('format_maschinenlesbarkeit_A.csv', 'format_maschinenlesbarkeit'),
             ('granularitaet_A.csv', 'granularitaet'),
             ('schemabindung_A.csv', 'schemabindung')]:
    for r in load(f): A[r['relativer_pfad']][k] = sc(r['score'])
for f, k in [('erstellungskontext_A.csv', 'erstellungskontext'),
             ('kontextabhaengigkeit_A.csv', 'kontextabhaengigkeit')]:
    for r in load(f): A[r['id']][k] = sc(r['score'])

# B: Schlüssel = B_<Thread-ID>
B = C.defaultdict(dict)
for f, k in [('format_maschinenlesbarkeit_B.csv', 'format_maschinenlesbarkeit'),
             ('granularitaet_B.csv', 'granularitaet'),
             ('erstellungskontext_B.csv', 'erstellungskontext'),
             ('kontextabhaengigkeit_B.csv', 'kontextabhaengigkeit'),
             ('autorenschaft_B.csv', 'autorenschaft')]:
    for r in load(f): B['B_' + r['id'].strip()][k] = sc(r['score'])

# Log: parent_id -> Pfad für A über die URL (encoding='utf-8' ist unter Windows nötig)
L = [json.loads(l) for l in open(LOG, encoding='utf-8') if l.strip()]
pid2pfad = {}
for x in L:
    for c in x['chunks']:
        if c['parent_id'].startswith('A_'):
            rel = c['url'].split('/doc/src/sgml/')[-1]
            if rel.startswith('ref/'):
                pfad = 'quelle_A_docs_ref/' + rel[4:]
            elif rel.startswith('func/'):
                pfad = 'quelle_A_docs_func/' + rel[5:]
            else:
                pfad = 'quelle_A_docs/' + rel
            old = pid2pfad.setdefault(c['parent_id'], pfad)
            assert old == pfad, (c['parent_id'], old, pfad)

rows = []
for pid, pfad in sorted(pid2pfad.items()):
    if pfad not in A:
        print('A nicht gefunden:', pid, pfad); continue
    rows.append({'id': pid, 'quelle': 'A', 'pfad': pfad, **A[pfad]})
# nicht abgerufene A-Dokumente behalten den Pfad als ID (für die Gesamtmittel)
abg = set(pid2pfad.values())
for pfad, v in A.items():
    if pfad not in abg: rows.append({'id': pfad, 'quelle': 'A', 'pfad': pfad, **v})
for bid, v in B.items():
    rows.append({'id': bid, 'quelle': 'B', 'pfad': '', **v})

cols = ['id', 'quelle', 'pfad', 'format_maschinenlesbarkeit', 'granularitaet', 'erstellungskontext',
        'kontextabhaengigkeit', 'autorenschaft', 'schemabindung']
with open(os.path.join(ERG, 'indikatoren_je_dokument.csv'), 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=cols); w.writeheader()
    for r in rows: w.writerow({c: r.get(c, '') for c in cols})

nb = {c['parent_id'] for x in L for c in x['chunks'] if c['parent_id'].startswith('B_')}
print('A abgerufen:', len(pid2pfad), 'davon gefunden:', sum(p in A for p in pid2pfad.values()))
print('B abgerufen:', len(nb), 'davon gefunden:', sum(b in B for b in nb))
print('Zeilen gesamt:', len(rows), '(A', sum(r['quelle'] == 'A' for r in rows), ', B', sum(r['quelle'] == 'B' for r in rows), ')')
print('Geschrieben: ergebnisse/indikatoren_je_dokument.csv')