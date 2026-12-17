"""Export the four built-in reports. Never include uploads, credentials or API calls."""

import json
import sqlite3
from pathlib import Path

from data import DATABASE, EXAMPLES


def build():
    reports = {}
    db = sqlite3.connect(f"file:{DATABASE}?mode=ro", uri=True)
    try:
        db.row_factory = sqlite3.Row
        for title, (question, sql) in EXAMPLES.items():
            reports[title] = {
                "question": question,
                "sql": sql,
                "rows": list(map(dict, db.execute(sql))),
            }
    finally:
        db.close()
    target = Path(__file__).parent / "demo" / "reports.json"
    target.write_text(json.dumps(reports, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
