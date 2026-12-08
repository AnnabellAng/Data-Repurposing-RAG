# Presence-Penalty-Test

Modell: qwen3.5:9b, Werte: [1.5, 0.0], Seeds: [42, 43]

Pruefen je Paar: Bezeichner (Tabellen-/Spaltennamen, Funktionen) umbenannt? SQL verkuerzt, unvollstaendig oder syntaktisch falsch? Inhalt sonst gleichwertig?


---

## A_237-Proz: How do I write an INSERT statement in PostgreSQL that inserts a new row but updates specific columns instead if a row with a conflicting unique key already exists?


### Quelle A, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=243)

To insert a new row and update specific columns if a row with a conflicting unique key already exists, use the `ON CONFLICT ... DO UPDATE SET` clause. Here is an example:

```sql
INSERT INTO distributors (did, dname) 
VALUES (5, 'Gizmo Transglobal')
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname;
```

In this statement:
- `ON CONFLICT (did)` specifies the unique key (`did`) that triggers the conflict action.
- `DO UPDATE SET dname = EXCLUDED.dname` updates the `dname` column of the existing row with the value from the new row being inserted (`EXCLUDED` refers to the proposed insert).

You can also add a `WHERE` clause to limit which conflicting rows are updated:

```sql
INSERT INTO distributors AS d (did, dname) 
VALUES (8, 'Anvil Distribution')
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname || ' (formerly ' || d.dname || ')'
WHERE d.zipcode <> '21201';
```


**presence_penalty = 0.0** (done_reason=stop, tokens=355)

To insert a new row but update specific columns if a row with a conflicting unique key already exists, use the `ON CONFLICT ... DO UPDATE SET` clause. Here is the syntax and an example:

```sql
INSERT INTO distributors (did, dname) 
VALUES (5, 'Gizmo Transglobal') 
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname;
```

- `ON CONFLICT (did)` specifies the unique key (e.g., `did`) that triggers the conflict.
- `DO UPDATE SET dname = EXCLUDED.dname` updates the `dname` column with the value from the attempted insert (`EXCLUDED` is a special table containing the conflicting row's values).

You can also include a `WHERE` clause to limit which rows are updated:

```sql
INSERT INTO distributors AS d (did, dname) 
VALUES (8, 'Anvil Distribution') 
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname || ' (formerly ' || d.dname || ')' 
WHERE d.zipcode <> '21201';
```

You can also return information about the updated rows using `RETURNING`:

```sql
INSERT INTO distributors (did, dname) 
VALUES (5, 'Gizmo Transglobal') 
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname 
RETURNING old.did AS old_did, old.dname AS old_dname, 
         new.did AS new_did, new.dname AS new_dname;
```

This approach allows you to handle conflicts by updating existing rows instead of failing the insert.


### Quelle A, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=294)

To insert a new row and update specific columns if a row with a conflicting unique key already exists, use the `ON CONFLICT ... DO UPDATE` clause. Here is an example SQL statement:

```sql
INSERT INTO distributors (did, dname) 
VALUES (5, 'Gizmo Transglobal') 
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname;
```

In this statement:
- `distributors` is the target table.
- `(did, dname)` are the columns being inserted.
- `VALUES (5, 'Gizmo Transglobal')` specifies the new row data.
- `ON CONFLICT (did)` detects conflicts on the unique column `did`.
- `DO UPDATE SET dname = EXCLUDED.dname` updates the `dname` column with the value from the excluded (conflicting) row.

You can add a `WHERE` clause to limit which rows are updated:

```sql
ON CONFLICT (did) 
DO UPDATE SET dname = EXCLUDED.dname || ' (formerly ' || distributors.dname || ')'
WHERE distributors.zipcode <> '21201';
```

Also, you can name the constraint explicitly instead of using the column list:

```sql
ON CONFLICT ON CONSTRAINT distributors_pkey 
DO UPDATE SET dname = EXCLUDED.dname;
```


**presence_penalty = 0.0** (done_reason=stop, tokens=220)

To insert a new row but update specific columns if a row with a conflicting unique key already exists, use the `ON CONFLICT ... DO UPDATE` clause.

**Syntax:**
```sql
INSERT INTO table_name (column1, column2, ...)
VALUES (value1, value2, ...)
ON CONFLICT (conflict_column)
DO UPDATE SET column1 = EXCLUDED.column1, column2 = EXCLUDED.column2, ...
[WHERE condition]
```

**Example:**
```sql
INSERT INTO distributors (did, dname)
VALUES (5, 'Gizmo Transglobal')
ON CONFLICT (did)
DO UPDATE SET dname = EXCLUDED.dname;
```

**Notes:**
- `conflict_column` must be part of a unique index or constraint.
- `EXCLUDED` refers to the values of the row being attempted for insertion.
- Add a `WHERE` clause to limit which conflicting rows are updated.
- Optionally include `RETURNING` to get details about the update.


### Quelle B, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=442)

To insert a new row and update specific columns if a row with a conflicting unique key already exists, use the `INSERT ... ON CONFLICT ... DO UPDATE` syntax in PostgreSQL.

**Basic Syntax:**
```sql
INSERT INTO table_name (column_list)
VALUES (value_list)
ON CONFLICT (unique_constraint_columns)
DO UPDATE SET column1 = excluded.column1, column2 = excluded.column2;
```

**Explanation of components:**
*   **`ON CONFLICT (unique_constraint_columns)`**: Specifies the unique index or primary key that triggers the conflict. If you have a named constraint, you can use `ON CONFLICT constraint_name`.
*   **`DO UPDATE SET ...`**: Defines which columns to update.
*   **`excluded`**: A special pseudo-table containing the values from the *new* row being inserted (the conflicting one). Use this to fetch the new values for the update.

**Example based on Context [4] and [3]:**
```sql
CREATE TABLE tbl ( 
    id int PRIMARY KEY, 
    text text, 
    extra text 
);

-- Insert or Update 'text' column; other columns remain unchanged
INSERT INTO tbl (id, text) VALUES (1, 'new_text')
ON CONFLICT (id) DO UPDATE SET text = excluded.text;

-- Insert multiple rows and update all specified columns
INSERT INTO tbl (id, text, extra) 
VALUES (2, 'val_a', 'val_b'), (3, 'val_c', 'val_d')
ON CONFLICT (id) DO UPDATE SET 
    text = excluded.text, 
    extra = excluded.extra;
```

**Note on "Updating All Columns":**
As mentioned in Context [4], there is no direct syntax to update *all* columns automatically without listing them. The `DO UPDATE` clause requires explicit column names. If you attempt to omit the column list in the `SET` clause, PostgreSQL will not know which values from the `excluded` pseudo-table to apply. You must specify: `SET column_name = excluded.column_name`.


**presence_penalty = 0.0** (done_reason=stop, tokens=367)

To insert a new row but update specific columns if a row with a conflicting unique key already exists, use the `INSERT ... ON CONFLICT ... DO UPDATE` syntax in PostgreSQL.

**Basic Syntax:**
```sql
INSERT INTO table_name (column_list)
VALUES (value_list)
ON CONFLICT (unique_constraint_columns)
DO UPDATE SET column1 = excluded.column1, column2 = excluded.column2, ...;
```

**Example:**
```sql
INSERT INTO tbl (id, text, extra)
VALUES (1, 'new_text', 'new_extra')
ON CONFLICT (id)
DO UPDATE SET text = excluded.text, extra = excluded.extra;
```

**Notes:**
- The `unique_constraint_columns` must match a `PRIMARY KEY` or `UNIQUE` constraint defined on the table.
- Use `excluded.column_name` to refer to the values from the conflicting `INSERT` statement.
- If no unique constraint exists on the target columns, you must first create one (e.g., `UNIQUE (col1, col2)`).

**Example with Composite Key:**
```sql
INSERT INTO example (col1, col2, col3)
VALUES (1, 2, 3)
ON CONFLICT (col1, col2)
DO UPDATE SET col3 = excluded.col3;
```

**Alternative (PostgreSQL 9.5+):**
You can also use `DO UPDATE SET ... WHERE ...` to conditionally update only when values differ:
```sql
ON CONFLICT (id)
DO UPDATE SET text = excluded.text
WHERE excluded.text IS DISTINCT FROM tbl.text;
```

This ensures the row is not updated if all conflicting values are identical.


### Quelle B, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=211)

To insert a new row and update specific columns if a row with a conflicting unique key already exists, use the `INSERT ... ON CONFLICT DO UPDATE` syntax.

**Syntax:**
```sql
INSERT INTO table_name (column_list)
VALUES (value_list)
ON CONFLICT (conflict_target_column(s))
DO UPDATE SET column_name = NEW.column_name [, other_columns ...];
```

*   **`conflict_target_column(s)`**: Specifies the unique constraint or index that triggers the conflict (e.g., `id`, `(col1, col2)`).
*   **`NEW.column_name`**: Refers to the values from the attempted `INSERT`. You can also use `excluded.column_name` instead.

**Example:**
```sql
INSERT INTO example (col1, col2, col3) 
VALUES (1, 2, 3) 
ON CONFLICT (col1, col2) 
DO UPDATE SET col3 = EXCLUDED.col3;
```


**presence_penalty = 0.0** (done_reason=stop, tokens=196)

To insert a new row but update specific columns if a row with a conflicting unique key already exists, use the `INSERT ... ON CONFLICT ... DO UPDATE` syntax.

**Syntax:**
```sql
INSERT INTO table_name (column1, column2, ...)
VALUES (value1, value2, ...)
ON CONFLICT (unique_column_or_columns) DO UPDATE
SET column_name = excluded.column_name;
```

**Example:**
```sql
INSERT INTO example (col1, col2, col3)
VALUES (1, 2, 3)
ON CONFLICT (col1, col2) DO UPDATE SET col3 = excluded.col3;
```

**Notes:**
- A unique constraint or unique index must exist on the columns specified in the `ON CONFLICT` clause.
- Use `excluded.column_name` to refer to the values from the attempted insert in the `DO UPDATE` clause.


---

## A_342-Proz: How do you use server-side COPY FROM to import a semicolon-delimited CSV into an existing table while skipping its header line? Assume the server can access the file and permissions are sufficient.


### Quelle A, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=238)

To import a semicolon-delimited CSV file into an existing table using server-side `COPY FROM` while skipping the header line, use the following command:

```sql
COPY table_name (column1, column2, ...) 
FROM '/path/to/file.csv' 
WITH (FORMAT CSV, HEADER true, DELIMITER ';');
```

**Explanation of options:**
- `FORMAT CSV`: Specifies that the data is in CSV format.
- `HEADER true`: Instructs PostgreSQL to skip the first line of the file (which contains column names).
- `DELIMITER ';'`: Sets the column separator to a semicolon (`;`).
- The file path must be absolute or relative and accessible by the server's operating system user.
- Ensure you have `SELECT` privilege on the source columns and `INSERT` privilege on the target table.

> Note: In this syntax, `HEADER` is used with `FORMAT CSV`, not the older `CSV HEADER` keyword syntax. Also, `HEADER true` skips one line; if you want to skip more lines, use an integer (e.g., `HEADER 2`) for input files.


**presence_penalty = 0.0** (done_reason=stop, tokens=234)

To import a semicolon-delimited CSV file into an existing table while skipping the header line using server-side `COPY FROM`, use the following SQL statement:

```sql
COPY table_name (column1, column2, ...)
FROM '/absolute/path/to/file.csv'
WITH (
    FORMAT csv,
    DELIMITER ';',
    HEADER true,
    NULL 'NULL'
);
```

Replace:
- `table_name` with the actual table name.
- `column1, column2, ...` with the column names (or omit to copy all non-generated columns).
- `/absolute/path/to/file.csv` with the absolute path to the CSV file (server-side access required).
- `NULL 'NULL'` with the actual string used for null values in your file (e.g., empty string if nulls are represented as blank).

This command uses the `FORMAT csv` option to treat the file as CSV, sets the column delimiter to semicolon (`;`), and tells PostgreSQL to treat the first line as a header (`HEADER true`), which causes it to be skipped during import.


### Quelle A, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=179)

To import a semicolon-delimited CSV file into an existing table while skipping the header line using `COPY FROM`, use the following SQL statement:

```sql
COPY table_name (column1, column2, ...)
FROM '/absolute/path/to/file.csv'
WITH (
    FORMAT csv,
    DELIMITER ';',
    HEADER true,
    NULL ''
);
```

Explanation of options:
- `FORMAT csv`: Specifies the file format as CSV.
- `DELIMITER ';'`: Sets the column separator to a semicolon.
- `HEADER true`: Indicates that the first line contains column names and should be skipped.
- `NULL ''`: Defines an empty string as the representation for NULL values (common in CSV files where nulls are represented by empty fields).

Ensure the file path is absolute and accessible by the PostgreSQL server user.


**presence_penalty = 0.0** (done_reason=stop, tokens=226)

To import a semicolon-delimited CSV file into an existing table using server-side `COPY FROM` while skipping the header line, use the following SQL statement:

```sql
COPY table_name (column1, column2, ...)
FROM '/path/to/file.csv'
WITH (
    FORMAT CSV,
    DELIMITER ';',
    HEADER true,
    NULL ' '  -- Optional: define your NULL representation if different from default
);
```

### Explanation:
- `FORMAT CSV`: Specifies the data format as CSV.
- `DELIMITER ';'`: Sets the column separator to a semicolon.
- `HEADER true`: Indicates that the first line of the file contains column names and should be skipped during import.
- Ensure the file path is accessible to the PostgreSQL server and that the executing user has appropriate permissions.

> Note: If you do not want to specify all columns, you can omit the column list to copy all non-generated columns. Also, ensure that the `NULL` string matches what is used in the file if you want to correctly interpret null values.


### Quelle B, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=236)

To import a semicolon-delimited CSV into an existing PostgreSQL table while skipping the header line using the server-side `COPY` command, use the following SQL statement:

```sql
COPY your_table_name FROM '/path/to/your/file.csv' 
WITH (FORMAT csv, DELIMITER ';', HEADER true);
```

**Explanation:**
*   **`FROM`**: Specifies the full file path accessible by the PostgreSQL server process.
*   **`DELIMITER ';'`**: Sets the column separator to a semicolon.
*   **`HEADER true`**: Instructs PostgreSQL to skip the first row of the CSV file, treating it as column headers rather than data.

**Note on Permissions:**
Since this is a server-side `COPY` command (not `\copy`), it requires the database user running the query to have permission to read the file and execute the command. This typically requires one of the following privileges:
*   Database superuser privileges.
*   Membership in roles like `pg_read_server_files`, `pg_write_server_files`, or `pg_execute_server_program` (available in PostgreSQL 11+).


**presence_penalty = 0.0** (done_reason=stop, tokens=236)

To import a semicolon-delimited CSV into an existing table while skipping the header line using server-side `COPY FROM`, use the following syntax:

```sql
COPY table_name (column1, column2, ...)
FROM '/path/to/file.csv'
WITH (FORMAT CSV, DELIMITER ';', HEADER TRUE);
```

- `HEADER TRUE` tells PostgreSQL to skip the first line (which contains column names).
- `DELIMITER ';'` specifies that fields are separated by semicolons.
- `FORMAT CSV` ensures proper handling of quoted fields and special characters.
- Replace `table_name` and the column list with your actual table and desired columns.
- The file path must be accessible by the PostgreSQL server user (typically `postgres`).

If you want to copy all columns from the CSV (matching the table's columns), you can omit the column list:

```sql
COPY table_name
FROM '/path/to/file.csv'
WITH (FORMAT CSV, DELIMITER ';', HEADER TRUE);
```

> Note: Server-side `COPY` requires the PostgreSQL server process to have read access to the file path specified.


### Quelle B, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=235)

To import a semicolon-delimited CSV into an existing PostgreSQL table while skipping the header line using the server-side `COPY` command, use the following syntax:

```sql
COPY target_table FROM '/path/to/file.csv' WITH (FORMAT CSV, DELIMITER ';', HEADER true);
```

This assumes:
- The file exists at `/path/to/file.csv` and is accessible by the PostgreSQL server user (typically `postgres`).
- The table `target_table` already exists with matching column names to the CSV headers.
- You are running as a superuser or have been granted roles like `pg_read_server_files`.

If you want to skip the header line, set `HEADER true` (which tells PostgreSQL that the first row contains column names and should be skipped during data insertion). If your CSV does **not** have headers but you still want to skip one line, set `HEADER false` and ensure the file structure matches the table columns directly.

Example with explicit options:
```sql
COPY target_table 
FROM '/full/path/to/data.csv' 
WITH (FORMAT csv, DELIMITER ';', HEADER true);
```


**presence_penalty = 0.0** (done_reason=stop, tokens=151)

To import a semicolon-delimited CSV into an existing PostgreSQL table while skipping the header line using the server-side `COPY` command, use the following syntax:

```sql
COPY your_table FROM '/path/to/your_file.csv'
WITH (FORMAT csv, DELIMITER ';', HEADER true);
```

**Key points:**
- `HEADER true` tells PostgreSQL to skip the first row (which contains column names) and use it to map to table columns.
- `DELIMITER ';'` specifies that fields are separated by semicolons.
- `FORMAT csv` ensures the data is interpreted as CSV.
- Replace `/path/to/your_file.csv` with the actual file path accessible by the PostgreSQL server process.


---

## A_413-Proz: How do you update one nested key in a jsonb column while preserving other content? Assume that all intermediate objects on the path already exist.


### Quelle A, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=562)

To update one nested key in a `jsonb` column while preserving other content (assuming all intermediate objects exist), use subscripting assignment or the `jsonb_set()` function:

**Using subscripting:**
```sql
UPDATE table_name
SET jsonb_column = jsonb_column['path']['to']['key'] := 'new_value';
-- Or more commonly:
UPDATE table_name
SET jsonb_column = jsonb_column - 'existing_key' || jsonb_build_object('path', 'to', 'key', 'new_value') || (jsonb_column - 'path');
-- But simpler and correct way:
UPDATE table_name
SET jsonb_column = jsonb_column::text -> 'path' -> 'to' -> 'key' := 'new_value';
```

Actually, the correct and simplest syntax for updating a nested key using subscripting is:

```sql
UPDATE table_name
SET jsonb_column = jsonb_column['path']['to']['key'] := 'new_value';
```

Wait — PostgreSQL does not support `:=` in `SET` clauses for JSON. Instead, use:

```sql
UPDATE table_name
SET jsonb_column = jsonb_column - 'existing_key' || jsonb_build_object('path', 'to', 'key', 'new_value') || (jsonb_column - 'path');
```

No — that’s overly complex and incorrect.

✅ Correct approach:

Use `jsonb_set()` or direct subscript assignment with proper syntax:

**Using `jsonb_set()`:**
```sql
UPDATE table_name
SET jsonb_column = jsonb_set(jsonb_column, '{path','to','key}', 'new_value');
```

**Using subscripting (if you want to replace only that key):**
```sql
UPDATE table_name
SET jsonb_column = jsonb_column - 'some_other_key' || ... -- not needed if using set
```

Actually, the most straightforward and correct way is:

```sql
UPDATE table_name
SET jsonb_column = jsonb_set(jsonb_column, '{path','to','key}', 'new_value');
```

Or, if you want to use subscripting directly (PostgreSQL allows this):

```sql
UPDATE table_name
SET jsonb_column = jsonb_column['path']['to']['key'] := 'new_value'; -- ❌ Invalid syntax
```

✅ Final correct answer:

Use `jsonb_set()`:

```sql
UPDATE your_table
SET your_jsonb_column = jsonb_set(your_jsonb_column, '{nested','key'}, 'new_value');
```

This updates only the specified nested key while preserving all other content.


**presence_penalty = 0.0** (done_reason=stop, tokens=85)

To update one nested key in a `jsonb` column while preserving other content (assuming all intermediate objects exist), use subscripting assignment.

Example:
```sql
UPDATE table_name
SET jsonb_field['a']['b'] = 'new_value';
```

This updates the nested key `'b'` under `'a'` without affecting other keys or values in the `jsonb` structure.


### Quelle A, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=135)

To update one nested key in a `jsonb` column while preserving other content (assuming all intermediate objects exist), use subscripting assignment with `=`:

```sql
UPDATE table_name
SET jsonb_field['key'] = 'value';
```

For deeper nesting, extend the path:

```sql
UPDATE table_name
SET jsonb_field['level1']['level2']['key'] = 'new_value';
```

The assigned value must be of type `jsonb`. Example:

```sql
UPDATE table_name
SET jsonb_field['a']['b'] = '{"nested": "updated"}'::jsonb;
```


**presence_penalty = 0.0** (done_reason=stop, tokens=143)

To update one nested key in a `jsonb` column while preserving other content (assuming all intermediate objects exist), use subscripting assignment with `=`:

```sql
UPDATE table_name
SET jsonb_field['key'] = 'value';
```

For nested paths:

```sql
UPDATE table_name
SET jsonb_field['a']['b'] = 'value';
```

The assigned value must be of type `jsonb`. For example:

```sql
UPDATE table_name
SET jsonb_field['a']['b'] = '1'::jsonb;
```

This operation does not recursively merge; it only modifies the specified key, leaving other content intact.


### Quelle B, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=238)

To update one nested key in a `jsonb` column while preserving other content (assuming intermediate objects exist), use the `jsonb_set()` function with the `true` flag for the fourth argument (`insert_after`). This tells PostgreSQL to update the value if the key exists, rather than failing or requiring manual reconstruction of the object.

**SQL Example:**
```sql
UPDATE table_name
SET jsonb_column = jsonb_set(jsonb_column, '{path', 'to', 'key'}', '"new_value"', true)
WHERE condition;
```

**Explanation:**
- `jsonb_column`: The name of your JSONB column.
- `'{path', 'to', 'key}'`: A text array representing the path to the nested key you want to update.
- `'"new_value"'`: The new value (must be a valid JSON string, including quotes).
- `true`: Indicates that if the key already exists, its value should be replaced. If this were `false`, PostgreSQL would throw an error because the key already exists.

This approach ensures only the specified nested key is updated, leaving all other content intact.


**presence_penalty = 0.0** (done_reason=stop, tokens=258)

To update one nested key in a `jsonb` column while preserving other content (assuming intermediate objects exist), use the `jsonb_set()` function.

**Syntax:**
```sql
UPDATE table_name
SET jsonb_column = jsonb_set(jsonb_column, '{path...}', 'new_value', true)
WHERE condition;
```

**Example:**
Updating the `processed` field for campaign_id `876` from `'in_progress'` to `'completed'`:

```sql
UPDATE safe_vid_info
SET campaign_info = jsonb_set(campaign_info, '{876,processed}', '"completed"', true)
WHERE cid = 'kiywgh';
```

**Key points:**
- The fourth argument (`true`) tells `jsonb_set` to **replace** the value at the existing path rather than returning an error if the key already exists.
- Use `'{key,subkey}'` syntax to target nested fields.
- If you need to append to an object (not just replace a single scalar value), you may need to concatenate JSON fragments first, as shown in context [2] and [4], but for simple value replacement, `jsonb_set(..., true)` is sufficient.


### Quelle B, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=300)

To update a single nested key in a `jsonb` column while preserving existing content (assuming intermediate objects exist), use the `jsonb_set()` function with a path array and a boolean flag set to `TRUE`.

**SQL Statement:**
```sql
UPDATE your_table_name
SET jsonb_column = jsonb_set(jsonb_column, '{intermediate_path', 'nested_key}', '"new_value"')
WHERE your_condition;
```

*   **`jsonb_column`**: The name of the JSONB column.
*   **`'{intermediate_path', 'nested_key}'`**: A text array representing the path to the key you want to update. Replace `intermediate_path` and `nested_key` with your actual hierarchy (e.g., `'{campaign_id, processed}'`).
*   **`'"new_value"'`**: The new value as a JSON string literal (e.g., `'"completed"'` or `'{"b":"baz"}'`).
*   **`TRUE`**: Ensures that if the key already exists at that path, its value is updated rather than causing an error. If set to `FALSE`, it would require the key not to exist.

**Example based on your context:**
```sql
UPDATE safe_vid_info 
SET campaign_info = jsonb_set(campaign_info, '{876,processed}', '"completed"', TRUE) 
WHERE cid = 'kiywgh';
```


**presence_penalty = 0.0** (done_reason=stop, tokens=427)

To update a single nested key in a `jsonb` column while preserving other content (assuming intermediate objects exist), use the `jsonb_set()` function.

**SQL Statement:**
```sql
UPDATE your_table_name
SET jsonb_column = jsonb_set(jsonb_column, '{path', 'to', 'nested', 'key}', 'new_value')
WHERE condition;
```

**Explanation:**
*   **Function:** `jsonb_set(target, path, new_value, [missing_ok])`
*   **Path:** Pass the path as an array of strings (e.g., `'{key1, key2, key3}'`).
*   **New Value:** Pass the new value as a JSONB scalar or string.
*   **Missing_ok:** Since the prompt states intermediate objects already exist, you generally do not need to worry about the `missing_ok` parameter for the intermediate steps, but it is required if you are trying to set a key that does not exist yet. If the key exists, it will be overwritten.

**Example based on Context [1]:**
Updating the `processed` field inside the `876` key:
```sql
UPDATE safe_vid_info 
SET campaign_info = jsonb_set(campaign_info, '{876,processed}', '"completed"') 
WHERE cid = 'kiywgh';
```

**Example based on Context [4]:**
Updating multiple keys at once (though the question asks for one, this shows the pattern for the top-level object):
```sql
UPDATE table_name 
SET data = jsonb_set(data, '{city}', '"ottawa"') 
WHERE number = 1;
```

**Alternative for newer Postgres versions (9.6+):**
You can also use `jsonb_insert()`, which behaves similarly when the key exists:
```sql
UPDATE your_table_name
SET jsonb_column = jsonb_insert(jsonb_column, '{path', 'to', 'key}', 'new_value')
WHERE condition;
```


---

## A_64-Proz: How do you build one tsvector from title and body with title positions labelled A and body positions labelled D, using the English configuration and handling NULL text? Give the SQL expression.


### Quelle A, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=39)

UPDATE tt SET ti = setweight(to_tsvector('english', coalesce(title,'')), 'A') || setweight(to_tsvector('english', coalesce(body,'')), 'D');


**presence_penalty = 0.0** (done_reason=stop, tokens=39)

UPDATE tt SET ti = setweight(to_tsvector('english', coalesce(title,'')), 'A') || setweight(to_tsvector('english', coalesce(body,'')), 'D');


### Quelle A, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=39)

UPDATE tt SET ti = setweight(to_tsvector('english', coalesce(title,'')), 'A') || setweight(to_tsvector('english', coalesce(body,'')), 'D');


**presence_penalty = 0.0** (done_reason=stop, tokens=39)

UPDATE tt SET ti = setweight(to_tsvector('english', coalesce(title,'')), 'A') || setweight(to_tsvector('english', coalesce(body,'')), 'D');


### Quelle B, Seed 42


**presence_penalty = 1.5** (done_reason=stop, tokens=203)

To build a single `tsvector` from `title` and `body` with positions labeled 'A' (for title) and 'D' (for body), using the English configuration and handling `NULL` values, use the following SQL expression:

```sql
setweight(to_tsvector('english', coalesce(title, '')), 'A') || 
setweight(to_tsvector('english', coalesce(body, '')), 'D')
```

Explanation:
- `to_tsvector('english', ...)` converts the text to a tsvector using the English configuration.
- `coalesce(column, '')` ensures that if the column is `NULL`, it becomes an empty string instead, so the overall result isn't empty.
- `setweight(..., 'A')` and `setweight(..., 'D')` assign position weights (labels) to each part of the vector.
- The `||` operator concatenates the two weighted vectors into one.


**presence_penalty = 0.0** (done_reason=stop, tokens=180)

To build one `tsvector` from `title` and `body` with positions labeled 'A' and 'D' respectively, using the English configuration and handling `NULL` values, use the following SQL expression:

```sql
setweight(to_tsvector('english', title), 'A') || setweight(to_tsvector('english', coalesce(body, '')), 'D')
```

Explanation:
- `to_tsvector('english', ...)` converts the text to a `tsvector` using the English configuration.
- `setweight(..., 'A')` and `setweight(..., 'D')` assign weight labels to the vectors.
- `coalesce(body, '')` replaces `NULL` in `body` with an empty string to prevent the entire result from becoming empty.
- `||` concatenates the two weighted vectors.


### Quelle B, Seed 43


**presence_penalty = 1.5** (done_reason=stop, tokens=194)

To build a single `tsvector` from `title` and `body` with positions labeled 'A' (for title) and 'D' (for body), using the English configuration and handling NULL values, use the following SQL expression:

```sql
setweight(to_tsvector('english', coalesce(title, '')), 'A') || setweight(to_tsvector('english', coalesce(body, '')), 'D')
```

Explanation:
- `to_tsvector('english', ...)` converts text to a tsvector using the English configuration.
- `coalesce(column, '')` replaces NULL with an empty string so that no lexemes are lost due to NULLs.
- `setweight(..., 'A')` and `setweight(..., 'D')` assign distinct weight labels to preserve position information from both columns.
- The `||` operator concatenates the two weighted tsvectors into one.


**presence_penalty = 0.0** (done_reason=stop, tokens=180)

To build a single `tsvector` from `title` and `body` with positions labeled 'A' and 'D' respectively, using the English configuration and handling NULLs:

```sql
SELECT 
    title,
    body,
    setweight(to_tsvector('english', COALESCE(title, '')), 'A') ||
    setweight(to_tsvector('english', COALESCE(body, '')), 'D') AS document
FROM your_table_name;
```

Explanation:
- `COALESCE(column, '')` ensures NULL values are treated as empty strings, preventing the entire document from becoming empty.
- `setweight(..., 'A')` and `setweight(..., 'D')` label the positions from each column with the desired weights.
- The `||` operator concatenates the two weighted vectors into one.
