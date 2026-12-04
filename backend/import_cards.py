"""Load the card CSV into a `cards` table. Safe to re-run: existing ids are updated.

Usage:  python import_cards.py cards.csv
"""
import csv
import json
import sys

from psycopg.types.json import Jsonb

from database import get_connection

COLUMNS = [
    "id", "source_url", "name", "set_name", "set_code", "card_number",
    "set_total", "series", "hp", "types", "supertype", "stage", "subtype",
    "rarity", "artist", "weakness", "resistance", "retreat_cost",
    "image_url", "attacks", "card_text", "warnings",
]

CREATE_TABLE = """
    CREATE TABLE IF NOT EXISTS cards (
        id TEXT PRIMARY KEY,
        source_url TEXT,
        name TEXT NOT NULL,
        set_name TEXT,
        set_code TEXT,
        card_number TEXT,
        set_total INTEGER,
        series TEXT,
        hp INTEGER,
        types JSONB NOT NULL DEFAULT '[]',
        supertype TEXT,
        stage TEXT,
        subtype TEXT,
        rarity TEXT,
        artist TEXT,
        weakness TEXT,
        resistance TEXT,
        retreat_cost INTEGER,
        image_url TEXT,
        attacks JSONB NOT NULL DEFAULT '[]',
        card_text TEXT,
        warnings JSONB NOT NULL DEFAULT '[]'
    )
"""

UPSERT = (
    "INSERT INTO cards (" + ", ".join(COLUMNS) + ") "
    "VALUES (" + ", ".join(["%s"] * len(COLUMNS)) + ") "
    "ON CONFLICT (id) DO UPDATE SET "
    + ", ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS if c != "id")
)


def blank_to_none(value):
    value = (value or "").strip()
    return value or None


def to_int(value):
    value = blank_to_none(value)
    try:
        return int(value) if value else None
    except ValueError:
        return None


def to_json(value):
    value = blank_to_none(value)
    return Jsonb(json.loads(value) if value else [])


def to_record(row):
    resistance = blank_to_none(row["resistance"])
    if resistance == "n/a":  # the CSV uses n/a for "no resistance"
        resistance = None

    return (
        row["id"],
        blank_to_none(row["source_url"]),
        row["name"].strip(),
        blank_to_none(row["set"]),  # "set" is an SQL keyword, so the column is set_name
        blank_to_none(row["set_code"]),
        blank_to_none(row["card_number"]),
        to_int(row["set_total"]),
        blank_to_none(row["series"]),
        to_int(row["hp"]),
        to_json(row["types"]),
        blank_to_none(row["supertype"]),
        blank_to_none(row["stage"]),
        blank_to_none(row["subtype"]),
        blank_to_none(row["rarity"]),
        blank_to_none(row["artist"]),
        blank_to_none(row["weakness"]),
        resistance,
        to_int(row["retreat_cost"]),
        blank_to_none(row["image_url"]),
        to_json(row["attacks"]),
        blank_to_none(row["card_text"]),
        to_json(row["warnings"]),
    )


def main(path):
    with open(path, newline="", encoding="utf-8-sig") as file:
        records = [to_record(row) for row in csv.DictReader(file)]

    with get_connection() as connection:
        connection.execute(CREATE_TABLE)
        with connection.cursor() as cursor:
            cursor.executemany(UPSERT, records)

    print(f"Imported {len(records)} cards")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "parsedOutput.csv")
