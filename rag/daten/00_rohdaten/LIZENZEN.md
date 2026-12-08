# Lizenzen der Rohdaten

## Quelle A – PostgreSQL-Dokumentation

Die Dateien in `quelle_A_docs/`, `quelle_A_docs_func/` und `quelle_A_docs_ref/` stammen aus `doc/src/sgml` des Repositorys https://github.com/postgres/postgres (Commit `78758d3`, 21.07.2026). Sie stehen unter der PostgreSQL License (https://www.postgresql.org/about/license):

```
PostgreSQL Database Management System
(also known as Postgres, formerly as Postgres95)

Portions Copyright © 1996-2026, The PostgreSQL Global Development Group

Portions Copyright © 1994, The Regents of the University of California

Permission to use, copy, modify, and distribute this software and its
documentation for any purpose, without fee, and without a written agreement
is hereby granted, provided that the above copyright notice and this
paragraph and the following two paragraphs appear in all copies.

IN NO EVENT SHALL THE UNIVERSITY OF CALIFORNIA BE LIABLE TO ANY PARTY FOR
DIRECT, INDIRECT, SPECIAL, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, INCLUDING
LOST PROFITS, ARISING OUT OF THE USE OF THIS SOFTWARE AND ITS DOCUMENTATION,
EVEN IF THE UNIVERSITY OF CALIFORNIA HAS BEEN ADVISED OF THE POSSIBILITY OF
SUCH DAMAGE.

THE UNIVERSITY OF CALIFORNIA SPECIFICALLY DISCLAIMS ANY WARRANTIES,
INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND
FITNESS FOR A PARTICULAR PURPOSE. THE SOFTWARE PROVIDED HEREUNDER IS ON AN
"AS IS" BASIS, AND THE UNIVERSITY OF CALIFORNIA HAS NO OBLIGATIONS TO PROVIDE
MAINTENANCE, SUPPORT, UPDATES, ENHANCEMENTS, OR MODIFICATIONS.
```

## Quelle B – Stack Overflow

`quelle_B_final_merged.json` enthält Fragen und Antworten von https://stackoverflow.com. Die Beiträge stehen je nach Erstellungsdatum unter

- CC BY-SA 2.5 (vor dem 08.04.2011): https://creativecommons.org/licenses/by-sa/2.5/
- CC BY-SA 3.0 (08.04.2011 bis 01.05.2018): https://creativecommons.org/licenses/by-sa/3.0/
- CC BY-SA 4.0 (ab 02.05.2018): https://creativecommons.org/licenses/by-sa/4.0/

Die Lizenz, die Autor:innen von Frage und Antwort und der Link zum Originalbeitrag sind je Eintrag in den Feldern `license`, `author`, `answer_author` und `url` erfasst.

Die Rohdaten sind unverändert. Die daraus abgeleiteten Dateien in `01_unified/` und `02_chunks/` wurden bereinigt (HTML entfernt, Frage und Antwort zusammengeführt, in Chunks zerlegt) und stehen unter derselben Lizenz wie der jeweilige Ausgangsbeitrag.