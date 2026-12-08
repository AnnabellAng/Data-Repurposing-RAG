#!/usr/bin/env bash
# Prüfung der Referenzantworten des Fragenkatalogs gegen eine reale PostgreSQL-Instanz.
# Läuft im offiziellen Docker-Image postgres:18 (als root im Container).
# Ausgabe: /tmp/ergebnis.txt
#
# Jeder Test beginnt mit einer Zeile "### <ID>" und "Erwartet: ...".
# Fehlermeldungen (ERROR/FATAL) sind bei manchen Tests ausdrücklich erwartet.

OUT="${OUT:-/tmp/ergebnis.txt}"
export PGUSER="${PGUSER:-postgres}"
DB=katalog
exec > "$OUT" 2>&1
for i in $(seq 1 30); do pg_isready -q && break; sleep 1; done

P()  { psql -X -q -v ON_ERROR_STOP=0 -P pager=off -d "$DB" "$@"; }   # SQL in Testdatenbank
t()  { echo; echo "###################################################################"; echo "### $1"; echo "Erwartet: $2"; echo "-------------------------------------------------------------------"; }

echo "Testlauf: $(date -Iseconds)"
psql -X -At -d postgres -c "SELECT version();"
psql -X -At -d postgres -c "SHOW server_version;"
psql -X -q -d postgres -c "DROP DATABASE IF EXISTS $DB;" -c "DROP DATABASE IF EXISTS ragtest;" -c "DROP DATABASE IF EXISTS restored;" -c "CREATE DATABASE $DB;"

########################################################################
# Rang 1 – Data Definition
########################################################################
t A_139-Fakt "erstes und zweites INSERT ok (gleiche E-Mail, anderer Tenant); drittes INSERT -> ERROR duplicate key"
P <<'SQL'
CREATE TABLE ddl_users (tenant_id int NOT NULL, email text NOT NULL, UNIQUE (tenant_id, email));
INSERT INTO ddl_users VALUES (1, 'a@x.de');
INSERT INTO ddl_users VALUES (2, 'a@x.de');
INSERT INTO ddl_users VALUES (1, 'a@x.de');
SELECT * FROM ddl_users ORDER BY tenant_id;
SQL

t A_139-Proz "Spaltentyp bigint, attidentity = a (ALWAYS); Werte 1, 2 automatisch vergeben"
P <<'SQL'
CREATE TABLE ddl_ident (id bigint GENERATED ALWAYS AS IDENTITY, v text);
INSERT INTO ddl_ident (v) VALUES ('x'), ('y');
SELECT * FROM ddl_ident;
SELECT format_type(atttypid, atttypmod) AS typ, attidentity FROM pg_attribute
 WHERE attrelid = 'ddl_ident'::regclass AND attname = 'id';
SQL

t A_139-TS "nicht-volatiler Default: relfilenode unverändert (kein Rewrite); volatiler Default (random()): relfilenode geändert (Rewrite)"
P <<'SQL'
CREATE TABLE ddl_big AS SELECT g AS id FROM generate_series(1, 100000) g;
SELECT pg_relation_filenode('ddl_big') AS vorher \gset
ALTER TABLE ddl_big ADD COLUMN c_const int NOT NULL DEFAULT 5;
SELECT pg_relation_filenode('ddl_big') AS nach_const \gset
SELECT attname, atthasmissing AS als_metadaten_gespeichert FROM pg_attribute WHERE attrelid='ddl_big'::regclass AND attname='c_const';
ALTER TABLE ddl_big ADD COLUMN c_vol float8 NOT NULL DEFAULT random();
SELECT pg_relation_filenode('ddl_big') AS nach_volatil \gset
SELECT :vorher AS vorher, :nach_const AS nach_nicht_volatil, :nach_volatil AS nach_volatil,
       (:vorher = :nach_const) AS kein_rewrite_bei_konstantem_default,
       (:nach_const <> :nach_volatil) AS rewrite_bei_volatilem_default;
SQL

########################################################################
# Rang 2 – Getting Started
########################################################################
t A_122-Fakt "psql ohne Argumente als OS-Nutzer alice versucht Datenbank \"alice\" (Fehler: database \"alice\" does not exist)"
id alice >/dev/null 2>&1 || useradd -m alice
psql -X -q -d postgres -c "DROP ROLE IF EXISTS alice;" -c "CREATE ROLE alice LOGIN;"
su - alice -c "env -u PGUSER -u PGDATABASE -u PGHOST psql -X -c 'SELECT current_database();'"
echo "--- Gegenprobe: Datenbank alice anlegen, dann erneut ohne Argumente"
psql -X -q -d postgres -c "CREATE DATABASE alice OWNER alice;"
su - alice -c "env -u PGUSER -u PGDATABASE -u PGHOST psql -X -At -c 'SELECT current_user, current_database();'"
psql -X -q -d postgres -c "DROP DATABASE alice;"

t A_122-Proz "createdb ragtest erfolgreich; psql -d ragtest meldet current_database = ragtest"
createdb ragtest && psql -X -At -d ragtest -c "SELECT current_database();"

t A_122-TS "createdb mit falschem Socket-Verzeichnis -> 'connection to server on socket \"/tmp/kein_server/.s.PGSQL.5432\" failed: No such file or directory'"
createdb -h /tmp/kein_server testdb_x
echo "--- tatsächliches Socket-Verzeichnis des Servers:"
P -At -c "SHOW unix_socket_directories;"

########################################################################
# Rang 3 – Date/Time Functions and Operators
########################################################################
t A_407-Fakt "2026-10-01 00:00:00"
P -c "SELECT date_trunc('month', TIMESTAMP '2026-10-11 15:30:00');"

t A_407-Proz "1.5 (Stunden, mit Nachkommaanteil)"
P -c "SELECT EXTRACT(EPOCH FROM (TIMESTAMPTZ '2026-01-01 12:00+00' - TIMESTAMPTZ '2026-01-01 10:30+00')) / 3600.0 AS stunden;"

t A_407-TS "Europe/Berlin: über Zeitumstellung März -> 23:00:00 (nicht 1 day); Oktober -> 1 day 01:00:00"
P <<'SQL'
SET timezone = 'Europe/Berlin';
SELECT TIMESTAMPTZ '2026-03-29 12:00' - TIMESTAMPTZ '2026-03-28 12:00' AS maerz,
       TIMESTAMPTZ '2026-10-25 12:00' - TIMESTAMPTZ '2026-10-24 12:00' AS oktober;
SQL

########################################################################
# Rang 4 – Insert
########################################################################
t A_237-Fakt "alle drei Varianten (DEFAULT, Spalte weglassen, DEFAULT VALUES) vergeben automatisch id 1, 2, 3"
P <<'SQL'
CREATE TABLE ins_t (id int GENERATED ALWAYS AS IDENTITY, v text);
INSERT INTO ins_t (id, v) VALUES (DEFAULT, 'mit DEFAULT');
INSERT INTO ins_t (v) VALUES ('Spalte weggelassen');
INSERT INTO ins_t DEFAULT VALUES;
SELECT * FROM ins_t ORDER BY id;
SQL

t A_237-Proz "nach Upsert: id 1 hat value = new (keine zweite Zeile)"
P <<'SQL'
CREATE TABLE ins_up (id int PRIMARY KEY, value text);
INSERT INTO ins_up VALUES (1, 'old');
INSERT INTO ins_up (id, value) VALUES (1, 'new') ON CONFLICT (id) DO UPDATE SET value = EXCLUDED.value;
SELECT * FROM ins_up;
SQL

t A_237-TS "Zeile 'skip' wird nicht eingefügt (RETURN NULL, INSERT 0 0); 'abc' wird verändert als 'ABC' eingefügt (RETURN NEW)"
P <<'SQL'
CREATE TABLE ins_trg (v text);
CREATE FUNCTION ins_trg_f() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.v = 'skip' THEN RETURN NULL; END IF;
  NEW.v := upper(NEW.v);
  RETURN NEW;
END $$;
CREATE TRIGGER ins_trg_t BEFORE INSERT ON ins_trg FOR EACH ROW EXECUTE FUNCTION ins_trg_f();
\set QUIET off
INSERT INTO ins_trg VALUES ('skip');
INSERT INTO ins_trg VALUES ('abc');
\set QUIET on
SELECT * FROM ins_trg;
SQL

########################################################################
# Rang 5 – JSON Types
########################################################################
t A_72-Fakt "t (Schlüssel a vorhanden, auch mit Wert null), f (c fehlt), f (a nur verschachtelt, nicht top-level)"
P -c "SELECT '{\"a\":null,\"b\":1}'::jsonb ? 'a' AS a_toplevel, '{\"a\":null,\"b\":1}'::jsonb ? 'c' AS c, '{\"x\":{\"a\":1}}'::jsonb ? 'a' AS a_verschachtelt;"

t A_72-Proz "Wert v, Typ text"
P -c "SELECT '{\"k\":\"v\"}'::jsonb ->> 'k' AS wert, pg_typeof('{\"k\":\"v\"}'::jsonb ->> 'k') AS typ;"

t A_72-TS "json behält beide Schlüssel; jsonb behält nur einen (letzten) Wert: {\"a\": 2}"
P -c "SELECT '{\"a\":1,\"a\":2}'::json AS als_json, '{\"a\":1,\"a\":2}'::jsonb AS als_jsonb, ('{\"a\":1,\"a\":2}'::json)::jsonb AS json_zu_jsonb;"

########################################################################
# Rang 6 – PL/pgSQL
########################################################################
t A_9-Fakt "NOTICE: FOUND nach PERFORM ohne Zeile = f; nach PERFORM mit Zeile = t"
P <<'SQL'
DO $$
BEGIN
  PERFORM 1 WHERE false;  RAISE NOTICE 'FOUND nach PERFORM ohne Zeile = %', FOUND;
  PERFORM 1;              RAISE NOTICE 'FOUND nach PERFORM mit Zeile  = %', FOUND;
END $$;
SQL

t A_9-Proz "NOTICE: 3 Zeilen, Typ bigint"
P <<'SQL'
CREATE TABLE pl_t (value int);
INSERT INTO pl_t VALUES (1),(2),(3);
DO $$
DECLARE n bigint;
BEGIN
  UPDATE pl_t SET value = value + 1;
  GET DIAGNOSTICS n = ROW_COUNT;
  RAISE NOTICE 'ROW_COUNT = %, Typ %', n, pg_typeof(n);
END $$;
SQL

t A_9-TS "NOTICE: FOUND bleibt f nach EXECUTE, obwohl ROW_COUNT = 3"
P <<'SQL'
DO $$
DECLARE n bigint;
BEGIN
  PERFORM 1 WHERE false;                         -- FOUND = false
  EXECUTE 'UPDATE pl_t SET value = value + 1';   -- betrifft 3 Zeilen
  GET DIAGNOSTICS n = ROW_COUNT;
  RAISE NOTICE 'FOUND nach EXECUTE = %, ROW_COUNT = %', FOUND, n;
END $$;
SQL

########################################################################
# Rang 7 – Server Setup and Operation
########################################################################
t A_93-Fakt "pg_reload_conf = t"
P -c "SELECT pg_reload_conf();"

t A_93-Proz "listen_addresses hat context = postmaster (Änderung erfordert Neustart); pg_hba.conf-Regeln vom Typ host vorhanden; pg_hba wird per Reload neu geladen"
P <<'SQL'
SELECT name, setting, context FROM pg_settings WHERE name = 'listen_addresses';
SELECT line_number, type, database, user_name, address, auth_method FROM pg_hba_file_rules ORDER BY line_number;
SQL

t A_93-TS "zweiter Serverstart auf demselben Datenverzeichnis -> FATAL: lock file \"postmaster.pid\" already exists (Hinweis auf laufende PID)"
echo "--- Inhalt postmaster.pid (Zeile 1 = PID, Zeile 2 = Datenverzeichnis):"
head -n 2 "$PGDATA/postmaster.pid"
BIN=$(dirname "$(readlink -f "$(command -v pg_ctl)")")
su postgres -c "$BIN/postgres -D '$PGDATA' -p 5499 -k /tmp" 2>&1 | head -n 3

########################################################################
# Rang 8 – COPY
########################################################################
t A_342-Fakt "Spalte v ist NULL (ist_null = t), wenn im Textformat \\N übergeben wird"
P <<'SQL'
CREATE TABLE cp_null (id int, v text);
COPY cp_null FROM STDIN;
1	\N
2	text
\.
SELECT id, v, v IS NULL AS ist_null FROM cp_null ORDER BY id;
SQL

t A_342-Proz "2 Zeilen importiert, Kopfzeile übersprungen"
printf 'id;name\n1;Anna\n2;Ben\n' > /tmp/semikolon.csv
chmod 644 /tmp/semikolon.csv
P <<'SQL'
CREATE TABLE cp_csv (id int, name text);
COPY cp_csv FROM '/tmp/semikolon.csv' WITH (FORMAT csv, DELIMITER ';', HEADER true);
SELECT * FROM cp_csv ORDER BY id;
SQL

t A_342-TS "ERROR invalid input syntax for type integer; KEINE NOTICE des Triggers (Trigger wird nie erreicht)"
P <<'SQL'
CREATE TABLE cp_trg (n int);
CREATE FUNCTION cp_trg_f() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE NOTICE 'Trigger erreicht'; NEW.n := 0; RETURN NEW; END $$;
CREATE TRIGGER cp_trg_t BEFORE INSERT ON cp_trg FOR EACH ROW EXECUTE FUNCTION cp_trg_f();
COPY cp_trg FROM STDIN;
abc
\.
SELECT count(*) AS zeilen FROM cp_trg;
SQL

########################################################################
# Rang 9 – libpq (C-Programm; benötigt gcc und libpq-dev im Container)
########################################################################
t A_157-Fakt/Proz "Status PGRES_TUPLES_OK; Ergebnis name = Anna (Parameter 42 getrennt übergeben)"
P -c "CREATE TABLE lp_t (id int, name text); INSERT INTO lp_t VALUES (42, 'Anna');"
if ! command -v gcc >/dev/null 2>&1; then
  echo "--- installiere gcc und libpq-dev (benötigt Internet im Container) ..."
  (apt-get update -qq && apt-get install -y -qq gcc libpq-dev) >/tmp/apt.log 2>&1 || echo "Installation fehlgeschlagen, siehe /tmp/apt.log"
fi
cat > /tmp/lp.c <<'C'
#include <stdio.h>
#include <libpq-fe.h>
int main(void) {
  PGconn *conn = PQconnectdb("dbname=katalog user=postgres");
  if (PQstatus(conn) != CONNECTION_OK) { printf("Verbindung fehlgeschlagen: %s", PQerrorMessage(conn)); return 1; }
  const char *values[] = {"42"};
  PGresult *r = PQexecParams(conn, "SELECT name FROM lp_t WHERE id=$1", 1, NULL, values, NULL, NULL, 0);
  printf("Status: %s (PGRES_TUPLES_OK? %s)\n", PQresStatus(PQresultStatus(r)),
         PQresultStatus(r) == PGRES_TUPLES_OK ? "ja" : "nein");
  if (PQresultStatus(r) == PGRES_TUPLES_OK) printf("name = %s\n", PQgetvalue(r, 0, 0));
  PQclear(r); PQfinish(conn); return 0;
}
C
INC=$(pg_config --includedir 2>/dev/null || echo /usr/include/postgresql)
gcc -o /tmp/lp /tmp/lp.c -I"$INC" -lpq 2>&1 && /tmp/lp

t A_157-TS "nach Fehler in expliziter Transaktion: ERROR current transaction is aborted; nach ROLLBACK funktioniert dieselbe Verbindung wieder; ROLLBACK TO SAVEPOINT ebenso"
P <<'SQL'
BEGIN;
SELECT 1/0;
SELECT 'zweite Abfrage';
ROLLBACK;
SELECT 'nach ROLLBACK ok' AS ergebnis;
BEGIN;
SAVEPOINT sp;
SELECT 1/0;
ROLLBACK TO SAVEPOINT sp;
SELECT 'nach ROLLBACK TO SAVEPOINT ok' AS ergebnis;
COMMIT;
SQL

########################################################################
# Rang 10 – Queries
########################################################################
t A_148-Fakt "FETCH FIRST 2 ROWS WITH TIES liefert 3 Zeilen (Gleichstand bei 20); ohne ORDER BY -> ERROR"
P <<'SQL'
SELECT x FROM (VALUES (10),(20),(20),(30)) v(x) ORDER BY x FETCH FIRST 2 ROWS WITH TIES;
SELECT x FROM (VALUES (10),(20),(20),(30)) v(x) FETCH FIRST 2 ROWS WITH TIES;
SQL

t A_148-Proz "je group_id genau eine Zeile mit spätester event_time: g1 -> 03:00, g2 -> 05:00 (beide Varianten gleich)"
P <<'SQL'
CREATE TABLE q_ev (group_id text, event_time timestamp, info text);
INSERT INTO q_ev VALUES ('g1','2026-01-01 01:00','a'),('g1','2026-01-01 03:00','b'),('g2','2026-01-01 05:00','c'),('g2','2026-01-01 04:00','d');
SELECT DISTINCT ON (group_id) * FROM q_ev ORDER BY group_id, event_time DESC;
SELECT group_id, event_time, info FROM (
  SELECT *, row_number() OVER (PARTITION BY group_id ORDER BY event_time DESC) rn FROM q_ev) s WHERE rn = 1 ORDER BY group_id;
SQL

t A_148-TS "OFFSET 2: Zeilen tragen total = 5; OFFSET 10: 0 Zeilen, also kein Gesamtwert"
P <<'SQL'
SELECT g, count(*) OVER () AS total FROM generate_series(1,5) g ORDER BY g LIMIT 2 OFFSET 2;
SELECT g, count(*) OVER () AS total FROM generate_series(1,5) g ORDER BY g LIMIT 2 OFFSET 10;
SQL

########################################################################
# Rang 11 – Concurrency Control
########################################################################
t A_131-Fakt "deadlock_timeout = 1s (boot_val 1000 ms)"
P -c "SELECT name, setting, unit, boot_val FROM pg_settings WHERE name = 'deadlock_timeout';"

t A_131-Proz "während Sitzung 1 EXCLUSIVE hält: einfaches SELECT ok; INSERT und SELECT FOR UPDATE -> ERROR lock timeout"
P -c "CREATE TABLE orders (id int); INSERT INTO orders VALUES (1);"
P -c "BEGIN; LOCK TABLE orders IN EXCLUSIVE MODE; SELECT pg_sleep(4); COMMIT;" >/dev/null &
sleep 1
echo "--- plain SELECT:";      P -c "SET lock_timeout='1s'; SELECT count(*) FROM orders;"
echo "--- INSERT:";            P -c "SET lock_timeout='1s'; INSERT INTO orders VALUES (2);"
echo "--- SELECT FOR UPDATE:"; P -c "SET lock_timeout='1s'; SELECT * FROM orders FOR UPDATE;"
wait

t A_131-TS "eine der beiden SERIALIZABLE-Transaktionen scheitert mit 'could not serialize access due to read/write dependencies', obwohl verschiedene Zeilen aktualisiert werden"
P -c "CREATE TABLE doctors (id int PRIMARY KEY, on_call bool); INSERT INTO doctors VALUES (1,true),(2,true);"
P <<'SQL' > /tmp/ssi1.txt 2>&1 &
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM doctors WHERE on_call;
SELECT pg_sleep(2);
UPDATE doctors SET on_call = false WHERE id = 1;
COMMIT;
SQL
sleep 0.5
P <<'SQL' > /tmp/ssi2.txt 2>&1 &
BEGIN ISOLATION LEVEL SERIALIZABLE;
SELECT count(*) FROM doctors WHERE on_call;
SELECT pg_sleep(2);
UPDATE doctors SET on_call = false WHERE id = 2;
COMMIT;
SQL
wait
echo "--- Transaktion 1:"; grep -E "ERROR|DETAIL|COMMIT|ROLLBACK" /tmp/ssi1.txt || echo "(kein Fehler)"
echo "--- Transaktion 2:"; grep -E "ERROR|DETAIL|COMMIT|ROLLBACK" /tmp/ssi2.txt || echo "(kein Fehler)"
P -c "SELECT * FROM doctors ORDER BY id;"

########################################################################
# Rang 12 – Data Types
########################################################################
t A_47-Fakt "Werte werden ohne feste Skala gespeichert (unterschiedliche scale); 131072 Vorkommastellen ok, 131073 -> ERROR; 16383 Nachkommastellen ok, 16384 -> ERROR"
P <<'SQL'
CREATE TABLE dt_num (x numeric);
INSERT INTO dt_num VALUES (1.5), (1.123456789012345678901234567890), (123456789012345678901234567890);
SELECT x, scale(x) FROM dt_num;
SELECT length(repeat('9',131072)::numeric::text) AS vorkomma_131072_ok;
SELECT repeat('9',131073)::numeric IS NOT NULL AS vorkomma_131073;
SELECT scale(('0.' || repeat('1',16383))::numeric) AS nachkomma_16383_ok;
SELECT scale(('0.' || repeat('1',16384))::numeric) AS nachkomma_16384;
SQL

t A_47-Proz "open ok; foo -> ERROR check constraint; NULL -> ERROR not-null (CHECK-Variante); ENUM-Variante analog"
P <<'SQL'
CREATE TABLE dt_status (status text NOT NULL CHECK (status IN ('open','closed')));
INSERT INTO dt_status VALUES ('open');
INSERT INTO dt_status VALUES ('foo');
INSERT INTO dt_status VALUES (NULL);
CREATE TYPE dt_state AS ENUM ('open','closed');
CREATE TABLE dt_status2 (status dt_state NOT NULL);
INSERT INTO dt_status2 VALUES ('closed');
INSERT INTO dt_status2 VALUES ('foo');
SQL

t A_47-TS "TIMESTAMP ... +02 -> 2023-10-29 02:30:00 (Offset ignoriert); TIMESTAMPTZ ... +02 in UTC -> 2023-10-29 00:30:00+00"
P <<'SQL'
SET timezone = 'UTC';
SELECT TIMESTAMP '2023-10-29 02:30:00+02' AS ohne_zeitzone, TIMESTAMPTZ '2023-10-29 02:30:00+02' AS mit_zeitzone;
SQL

########################################################################
# Rang 13 – hstore
########################################################################
t A_22-Fakt "zwei Zeilen key/value, beide Spalten vom Typ text"
P <<'SQL'
CREATE EXTENSION IF NOT EXISTS hstore;
SELECT key, value, pg_typeof(key) AS typ_key, pg_typeof(value) AS typ_value FROM each('a=>1, b=>2'::hstore);
SQL

t A_22-Proz "\"a\"=>\"3\", \"b\"=>\"2\" (zusammengeführt; bei gleichem Schlüssel rechter Wert)"
P -c "SELECT 'a=>1'::hstore || 'b=>2, a=>3'::hstore AS ergebnis;"

t A_22-TS "mit GIN-Index und enable_seqscan=off: -> = Gleichheit bleibt Seq Scan; @> nutzt Bitmap Index Scan auf GIN; B-tree-Ausdrucksindex auf (attrs->'key') wird genutzt"
P <<'SQL'
CREATE TABLE hs (id int, attrs hstore);
INSERT INTO hs SELECT g, hstore('key', (g % 1000)::text) FROM generate_series(1, 20000) g;
CREATE INDEX hs_gin ON hs USING gin (attrs);
ANALYZE hs;
SET enable_seqscan = off;
EXPLAIN (COSTS off) SELECT * FROM hs WHERE attrs -> 'key' = '7';
EXPLAIN (COSTS off) SELECT * FROM hs WHERE attrs @> 'key=>7'::hstore;
CREATE INDEX hs_expr ON hs ((attrs -> 'key'));
EXPLAIN (COSTS off) SELECT * FROM hs WHERE attrs -> 'key' = '7';
SQL

########################################################################
# Rang 14 – JSON Functions and Operators
########################################################################
t A_413-Fakt "drei Zeilen (1, \"a\", {\"b\": 2}), Typ jsonb"
P -c "SELECT value, pg_typeof(value) FROM jsonb_array_elements('[1,\"a\",{\"b\":2}]'::jsonb);"

t A_413-Proz "{\"a\": {\"b\": \"new\", \"c\": 1}, \"d\": 2} – übrige Inhalte erhalten"
P <<'SQL'
CREATE TABLE js (id int, data jsonb);
INSERT INTO js VALUES (1, '{"a":{"b":"old","c":1},"d":2}');
UPDATE js SET data = jsonb_set(data, '{a,b}', '"new"'::jsonb) WHERE id = 1;
SELECT data FROM js;
SQL

t A_413-TS "{\"a\": {\"z\": 3}} – verschachteltes Objekt a wird ersetzt, nicht rekursiv zusammengeführt (x, y fehlen)"
P -c "SELECT '{\"a\":{\"x\":1,\"y\":2}}'::jsonb || '{\"a\":{\"z\":3}}'::jsonb AS ergebnis;"

########################################################################
# Rang 15 – Indexes
########################################################################
t A_10-Fakt "Plan nutzt den GiST-Index (Bitmap Index Scan on trgm_gist) für ILIKE '%abc%'"
P <<'SQL'
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE TABLE ix_txt (col text);
INSERT INTO ix_txt SELECT md5(g::text) FROM generate_series(1, 20000) g;
CREATE INDEX trgm_gist ON ix_txt USING gist (col gist_trgm_ops);
ANALYZE ix_txt;
SET enable_seqscan = off;
EXPLAIN (COSTS off) SELECT * FROM ix_txt WHERE col ILIKE '%abc%';
SQL

t A_10-Proz "CREATE INDEX CONCURRENTLY außerhalb Transaktion ok; innerhalb BEGIN -> ERROR cannot run inside a transaction block"
P <<'SQL'
CREATE TABLE ix_c (col int);
INSERT INTO ix_c SELECT g FROM generate_series(1, 10000) g;
CREATE INDEX CONCURRENTLY ix_c_idx ON ix_c (col);
BEGIN;
CREATE INDEX CONCURRENTLY ix_c_idx2 ON ix_c (col);
ROLLBACK;
SELECT indexrelid::regclass, indisvalid FROM pg_index WHERE indrelid = 'ix_c'::regclass;
SQL

t A_10-TS "häufiger Wert (90 % der Zeilen) -> Seq Scan; seltener Wert -> Index Scan bzw. Bitmap Scan (kostenbasierte Entscheidung)"
P <<'SQL'
CREATE TABLE ix_sel (col int, pad text);
INSERT INTO ix_sel SELECT CASE WHEN g % 10 = 0 THEN g ELSE 1 END, repeat('x', 50) FROM generate_series(1, 100000) g;
CREATE INDEX ix_sel_idx ON ix_sel (col);
ANALYZE ix_sel;
EXPLAIN SELECT * FROM ix_sel WHERE col = 1;
EXPLAIN SELECT * FROM ix_sel WHERE col = 500;
SQL

########################################################################
# Rang 16 – Arrays
########################################################################
t A_48-Fakt "3, NULL (Dimension 2 existiert nicht), NULL (leeres Array) – nicht 0"
P -c "SELECT array_length(ARRAY[1,2,3], 1) AS dim1, array_length(ARRAY[1,2,3], 2) AS dim2, array_length('{}'::int[], 1) AS leer;"

t A_48-Proz "2-D-Wert wird gespeichert (array_ndims 2); 1-D-Wert wird trotz integer[][] ebenfalls akzeptiert (array_ndims 1) -> Dimension nicht erzwungen"
P <<'SQL'
CREATE TABLE arr (a integer[][]);
INSERT INTO arr VALUES (ARRAY[[1,2],[3,4]]);
INSERT INTO arr VALUES (ARRAY[5,6,7]);
SELECT a, array_ndims(a) FROM arr;
SQL

t A_48-TS "mit CASE: {NULL,2,NULL,4,NULL}; mit FILTER: {2,4}"
P <<'SQL'
SELECT array_agg(CASE WHEN x % 2 = 0 THEN x ELSE NULL END) AS mit_case,
       array_agg(x) FILTER (WHERE x % 2 = 0)                AS mit_filter
FROM generate_series(1, 5) x;
SQL

########################################################################
# Rang 17 – Update
########################################################################
t A_178-Fakt "RETURNING gibt id 1, value 2 zurück"
P <<'SQL'
CREATE TABLE up_t (id int, value int);
INSERT INTO up_t VALUES (1, 1), (2, 1);
UPDATE up_t SET value = 2 WHERE id = 1 RETURNING id, value;
SQL

t A_178-Proz "target: id 1 -> A, id 2 -> B, id 3 unverändert (alt)"
P <<'SQL'
CREATE TABLE up_target (id int, value text);
CREATE TABLE up_source (id int, value text);
INSERT INTO up_target VALUES (1,'alt'),(2,'alt'),(3,'alt');
INSERT INTO up_source VALUES (1,'A'),(2,'B');
UPDATE up_target AS t SET value = s.value FROM up_source AS s WHERE t.id = s.id;
SELECT * FROM up_target ORDER BY id;
SQL

t A_178-TS "volle Seite (fillfactor 100): keine/kaum HOT-Updates; Seite mit Platz (fillfactor 50): (fast) alle Updates HOT"
P <<'SQL'
CREATE TABLE hot_full (id int PRIMARY KEY, v int) WITH (fillfactor = 100);
CREATE TABLE hot_free (id int PRIMARY KEY, v int) WITH (fillfactor = 50);
INSERT INTO hot_full SELECT g, 0 FROM generate_series(1, 1000) g;
INSERT INTO hot_free SELECT g, 0 FROM generate_series(1, 1000) g;
UPDATE hot_full SET v = 1;
UPDATE hot_free SET v = 1;
SELECT pg_stat_force_next_flush();
SELECT relname, n_tup_upd, n_tup_hot_upd FROM pg_stat_user_tables WHERE relname IN ('hot_full','hot_free') ORDER BY relname;
SQL

########################################################################
# Rang 18 – pg_dump
########################################################################
t A_222-Fakt "--inserts: INSERT INTO ...-Zeilen statt COPY; --column-inserts: INSERT mit Spaltenliste"
P -c "CREATE TABLE dump_t (id int, name text); INSERT INTO dump_t VALUES (1,'Anna'),(2,'Ben');"
echo "--- --inserts:";        pg_dump --inserts -t dump_t "$DB" | grep -E "^(INSERT|COPY)"
echo "--- --column-inserts:"; pg_dump --column-inserts -t dump_t "$DB" | grep -E "^(INSERT|COPY)"
echo "--- Standard:";         pg_dump -t dump_t "$DB" | grep -E "^(INSERT|COPY)"

t A_222-Proz "pg_restore -j 4 ohne Fehler; restored.dump_t enthält 2 Zeilen"
pg_dump -Fc -f /tmp/backup.dump "$DB" && createdb restored && pg_restore -j 4 -d restored /tmp/backup.dump 2>&1 | tail -n 5
psql -X -At -d restored -c "SELECT count(*) AS zeilen_dump_t FROM dump_t;"

t A_222-TS "sofortige FKs: jede erste Einfügung scheitert (ERROR foreign key); mit DEFERRABLE INITIALLY DEFERRED klappen beide Einfügungen in einer Transaktion"
P <<'SQL'
CREATE TABLE fk_a (id int PRIMARY KEY, b_id int);
CREATE TABLE fk_b (id int PRIMARY KEY, a_id int REFERENCES fk_a);
ALTER TABLE fk_a ADD FOREIGN KEY (b_id) REFERENCES fk_b;
INSERT INTO fk_a VALUES (1, 1);
INSERT INTO fk_b VALUES (1, 1);
CREATE TABLE fk_c (id int PRIMARY KEY, d_id int);
CREATE TABLE fk_d (id int PRIMARY KEY, c_id int REFERENCES fk_c DEFERRABLE INITIALLY DEFERRED);
ALTER TABLE fk_c ADD FOREIGN KEY (d_id) REFERENCES fk_d DEFERRABLE INITIALLY DEFERRED;
BEGIN;
INSERT INTO fk_c VALUES (1, 1);
INSERT INTO fk_d VALUES (1, 1);
COMMIT;
SELECT (SELECT count(*) FROM fk_c) AS c, (SELECT count(*) FROM fk_d) AS d;
SQL

########################################################################
# Rang 19 – Performance Tips
########################################################################
t A_167-Fakt "vor ANALYZE: 0 Statistikzeilen in pg_stats; nach ANALYZE: > 0, Schätzung im Plan passt"
P <<'SQL'
CREATE TABLE perf_t (col int);
ALTER TABLE perf_t SET (autovacuum_enabled = false);
INSERT INTO perf_t SELECT g % 10 FROM generate_series(1, 10000) g;
SELECT count(*) AS stats_vorher FROM pg_stats WHERE tablename = 'perf_t';
ANALYZE perf_t;
SELECT count(*) AS stats_nachher FROM pg_stats WHERE tablename = 'perf_t';
EXPLAIN SELECT * FROM perf_t WHERE col = 3;
SQL

t A_167-Proz "Plan mit geschätzten rows=... UND tatsächlichen 'actual time=... rows=... loops=...'"
P -c "EXPLAIN (ANALYZE) SELECT * FROM perf_t WHERE col = 3;"

t A_167-TS "work_mem 64kB: Sort Method external merge Disk; nach Erhöhung auf 64MB: quicksort Memory"
P <<'SQL'
SET work_mem = '64kB';
EXPLAIN (ANALYZE, COSTS off, TIMING off, SUMMARY off) SELECT g FROM generate_series(1, 200000) g ORDER BY g DESC;
SET work_mem = '64MB';
SHOW work_mem;
EXPLAIN (ANALYZE, COSTS off, TIMING off, SUMMARY off) SELECT g FROM generate_series(1, 200000) g ORDER BY g DESC;
SQL

########################################################################
# Rang 20 – Full Text Search
########################################################################
t A_64-Fakt "t"
P -c "SELECT to_tsvector('english', 'The dogs are running') @@ to_tsquery('english', 'run') AS treffer;"

t A_64-Proz "Titel-Lexeme mit Gewicht A, Body-Lexeme mit Gewicht D (D wird nicht angezeigt); bei NULL body kein NULL-Ergebnis"
P <<'SQL'
SELECT setweight(to_tsvector('english', coalesce('Running dogs','')), 'A')
    || setweight(to_tsvector('english', coalesce('a quick cat','')), 'D') AS beide,
       setweight(to_tsvector('english', coalesce('Running dogs','')), 'A')
    || setweight(to_tsvector('english', coalesce(NULL::text,'')), 'D')  AS body_null;
SQL

t A_64-TS "simple speichert 'running', english-Query sucht 'run' -> f; mit gleicher Konfiguration -> t"
P <<'SQL'
SELECT to_tsvector('simple','running') AS vektor_simple, to_tsquery('english','running') AS query_english,
       to_tsvector('simple','running') @@ to_tsquery('english','running') AS treffer_gemischt,
       to_tsvector('english','running') @@ to_tsquery('english','running') AS treffer_gleich;
SQL

########################################################################
# Rang 21 – Create Sequence
########################################################################
t A_315-Fakt "1, dann 11 (Schrittweite 10)"
P -c "CREATE SEQUENCE seq_step INCREMENT BY 10; SELECT nextval('seq_step') AS erster, nextval('seq_step') AS zweiter;"

t A_315-Proz "app_role kann nextval aufrufen (USAGE genügt); setval wird verweigert (dafür wäre UPDATE nötig)"
P <<'SQL'
DROP ROLE IF EXISTS app_role;
CREATE ROLE app_role;
CREATE SEQUENCE public.s;
GRANT USAGE ON SEQUENCE public.s TO app_role;
SET ROLE app_role;
SELECT nextval('public.s') AS nextval_als_app_role;
SELECT setval('public.s', 100);
RESET ROLE;
SQL

t A_315-TS "Insert mit Default nach Import expliziter ids -> ERROR duplicate key (Sequenz steht noch bei 1); nach setval funktioniert er"
P <<'SQL'
CREATE TABLE seq_imp (id serial PRIMARY KEY, v text);
INSERT INTO seq_imp (id, v) VALUES (1,'import'),(2,'import'),(3,'import');
INSERT INTO seq_imp (v) VALUES ('neu');
SELECT setval(pg_get_serial_sequence('seq_imp','id'), (SELECT max(id) FROM seq_imp));
INSERT INTO seq_imp (v) VALUES ('neu') RETURNING id;
SQL

########################################################################
# Rang 22 – Routine Maintenance
########################################################################
t A_28-Fakt "reloptions = {autovacuum_enabled=false}"
P -c "CREATE TABLE mt_av (id int); ALTER TABLE mt_av SET (autovacuum_enabled = false); SELECT relname, reloptions FROM pg_class WHERE relname = 'mt_av';"

t A_28-Proz "nach Löschen von 90 %: plain VACUUM verkleinert die Datei kaum; VACUUM (FULL) verkleinert sie deutlich"
P <<'SQL'
CREATE TABLE mt_bloat (id int, pad text) WITH (autovacuum_enabled = false);
INSERT INTO mt_bloat SELECT g, repeat('x', 100) FROM generate_series(1, 100000) g;
DELETE FROM mt_bloat WHERE id % 10 <> 0;
SELECT pg_size_pretty(pg_relation_size('mt_bloat')) AS nach_delete;
VACUUM mt_bloat;
SELECT pg_size_pretty(pg_relation_size('mt_bloat')) AS nach_vacuum;
VACUUM (FULL) mt_bloat;
SELECT pg_size_pretty(pg_relation_size('mt_bloat')) AS nach_vacuum_full;
SQL

t A_28-TS "solange eine ältere Transaktion offen ist: tote Zeilen 'not yet removable'; danach werden sie entfernt"
P -c "CREATE TABLE mt_dead (id int) WITH (autovacuum_enabled = false); INSERT INTO mt_dead SELECT generate_series(1,1000);"
P -c "BEGIN ISOLATION LEVEL REPEATABLE READ; SELECT count(*) FROM mt_dead; SELECT pg_sleep(5); COMMIT;" >/dev/null &
sleep 1
P -c "DELETE FROM mt_dead;"
echo "--- VACUUM während offener Transaktion:"
P -c "VACUUM (VERBOSE) mt_dead;" 2>&1 | grep -iE "tuples|removable|dead"
P -c "SELECT pid, backend_xmin, state FROM pg_stat_activity WHERE backend_xmin IS NOT NULL AND pid <> pg_backend_pid();"
wait
echo "--- VACUUM nach Ende der Transaktion:"
P -c "VACUUM (VERBOSE) mt_dead;" 2>&1 | grep -iE "tuples|removable|dead"

echo
echo "###################################################################"
echo "### ENDE – nicht automatisiert prüfbar: keine"
echo "Testlauf beendet: $(date -Iseconds)"
