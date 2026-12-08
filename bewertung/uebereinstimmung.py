"""Übereinstimmung des Bewertungsmodells mit der menschlichen Referenz (Kalibrierung, Validierung).
Aufruf: python uebereinstimmung.py ausgabe/urteile_validierung_v2.jsonl eingabe/referenz_validierung.csv"""
import sys, json, csv

try:
    sys.stdout.reconfigure(encoding="utf-8")  # Umlaute in der Windows-Konsole
except Exception:
    pass

def kappa(a, b, cats, weights=None):
    n = len(a); k = len(cats); ix = {c: i for i, c in enumerate(cats)}
    O = [[0]*k for _ in range(k)]
    for x, y in zip(a, b): O[ix[x]][ix[y]] += 1
    ra = [sum(r) for r in O]; cb = [sum(O[i][j] for i in range(k)) for j in range(k)]
    W = [[(abs(i-j)/(k-1) if weights == 'linear' else (0 if i == j else 1)) for j in range(k)] for i in range(k)]
    po = sum(W[i][j]*O[i][j] for i in range(k) for j in range(k))/n
    pe = sum(W[i][j]*ra[i]*cb[j] for i in range(k) for j in range(k))/n/n
    return float('nan') if pe == 0 else 1 - po/pe

judge = {}
for line in open(sys.argv[1], encoding="utf-8"):
    if line.strip():
        d = json.loads(line); judge[d['id']] = d
import re
ref, skipped = {}, []
for r in csv.DictReader(open(sys.argv[2], encoding="utf-8-sig", newline="")):
    r = {(k or "").strip().lstrip("\ufeff"): (" ".join(v) if isinstance(v, list) else (v or "")).strip()
         for k, v in r.items()}
    if re.fullmatch(r"[KV]-\d+", r.get("ID", "")) and r.get("Korrektheit", "").isdigit():
        ref[r["ID"]] = r
    else:
        skipped.append(r)
if skipped:
    print(f"Hinweis: {len(skipped)} Zeile(n) der Referenz übersprungen (keine gültige ID oder Korrektheit):")
    for r in skipped[:3]:
        print("  ", list(r.values())[:4])
fehlend = [i for i in judge if i not in ref]
if fehlend:
    sys.exit(f"Abbruch: Referenz fehlt für {len(fehlend)} Judge-IDs, z. B. {fehlend[:5]}. CSV prüfen.")
ids = [i for i in ref if i in judge]
print(f"{len(ids)} gemeinsame Antworten ({len(ref)} Referenz, {len(judge)} Judge)")
hk = [int(ref[i]['Korrektheit']) for i in ids]; jk = [int(judge[i]['correctness']['score']) for i in ids]
hf = [int(ref[i]['Falschaussage']) for i in ids]; jf = [int(judge[i]['false_statement']['score']) for i in ids]
he = [ref[i]['Enthaltung'] == 'ja' for i in ids]; je = [bool(judge[i]['abstention']) for i in ids]
ex = lambda a, b: sum(x == y for x, y in zip(a, b))/len(a)
print(f"Korrektheit:   exakt {ex(hk,jk):.1%} | κ_w linear {kappa(hk,jk,[0,1,2],'linear'):.2f} | "
      f"binär (2 vs. 0/1) exakt {ex([x==2 for x in hk],[x==2 for x in jk]):.1%}, κ {kappa([x==2 for x in hk],[x==2 for x in jk],[False,True]):.2f}")
print(f"Falschaussage: exakt {ex(hf,jf):.1%} | κ {kappa(hf,jf,[0,1]):.2f}")
print(f"Enthaltung:    exakt {ex(he,je):.1%} (Referenz {sum(he)}, Judge {sum(je)})")
print("\nAbweichungen:")
for i in ids:
    r, j = ref[i], judge[i]
    if int(r['Korrektheit']) != j['correctness']['score'] or int(r['Falschaussage']) != j['false_statement']['score']:
        print(f"\n{i} ({r['Frage-ID']}): Korrektheit Ref {r['Korrektheit']} / Judge {j['correctness']['score']} · "
              f"Falschaussage Ref {r['Falschaussage']} / Judge {j['false_statement']['score']}")
        print(f"  Ref:   {r['Begründung']} | {r['Falsche Aussagen']}")
        print(f"  Judge: {j['correctness']['reason']} | " + " | ".join(s['quote'] for s in j['false_statement']['statements']))