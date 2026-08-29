"""
app/core/db.py

For the team's actual machines: point DATABASE_URL at Postgres, e.g.
    postgresql://user:password@localhost:5432/tn_schemes
For this sandbox demo we use SQLite so it runs with zero external services.
Everything downstream (matcher.py) uses plain SQL via sqlite3/psycopg2-style
cursors, so switching later only touches this file.
"""
import sqlite3
import json
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "tn_schemes.db")
DB_PATH = os.path.abspath(DB_PATH)


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_schema():
    conn = get_connection()
    cur = conn.cursor()
    cur.executescript("""
    CREATE TABLE IF NOT EXISTS schemes (
        scheme_id TEXT PRIMARY KEY,
        name_en TEXT NOT NULL,
        department TEXT,
        category TEXT,
        description_en TEXT
    );

    CREATE TABLE IF NOT EXISTS eligibility_rules (
        rule_id TEXT PRIMARY KEY,
        scheme_id TEXT NOT NULL,
        attribute TEXT NOT NULL,
        operator TEXT NOT NULL,
        value TEXT NOT NULL,
        logic_group INTEGER NOT NULL DEFAULT 1,
        FOREIGN KEY (scheme_id) REFERENCES schemes(scheme_id)
    );
    """)
    conn.commit()
    conn.close()


def load_seed_data(schemes_path: str, rules_path: str):
    conn = get_connection()
    cur = conn.cursor()

    with open(schemes_path, encoding="utf-8") as f:
        schemes = json.load(f)
    for s in schemes:
        cur.execute(
            """INSERT OR REPLACE INTO schemes (scheme_id, name_en, department, category, description_en)
               VALUES (?, ?, ?, ?, ?)""",
            (s["scheme_id"], s["name_en"], s["department"], s.get("category"), s["full_text"]),
        )

    with open(rules_path, encoding="utf-8") as f:
        rules = json.load(f)
    for r in rules:
        cur.execute(
            """INSERT OR REPLACE INTO eligibility_rules (rule_id, scheme_id, attribute, operator, value, logic_group)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (r["rule_id"], r["scheme_id"], r["attribute"], r["operator"], r["value"], r["logic_group"]),
        )

    conn.commit()
    conn.close()
    return len(schemes), len(rules)


if __name__ == "__main__":
    init_schema()
    # backend/app/core/db.py -> repo_root/data/normalized/
    data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "..", "data", "normalized")
    n_schemes, n_rules = load_seed_data(
        os.path.join(data_dir, "normalized_schemes.json"),
        os.path.join(data_dir, "eligibility_rules.json"),
    )
    print(f"Loaded {n_schemes} schemes and {n_rules} rules into {DB_PATH}")
