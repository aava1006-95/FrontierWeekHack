
import os
import sqlite3

from contextlib import contextmanager
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[2]

SCHEMA_PATH = Path(__file__).with_name("schema.sql")


def get_database_path():
    configured_path = os.environ.get("DEEPDIVE_DB_PATH")

    if configured_path:
        return Path(configured_path).expanduser().resolve()

    return APP_ROOT / "data" / "deepdive.db"


@contextmanager
def database_connection(db_path=None):
    path = (
        Path(db_path).expanduser().resolve()
        if db_path is not None
        else get_database_path()
    )

    path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(
        path,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")

        with connection:
            yield connection

    finally:
        connection.close()


def initialize_database(db_path=None):
    schema = SCHEMA_PATH.read_text(encoding="utf-8")

    with database_connection(db_path) as connection:
        connection.executescript(
            "BEGIN;\n" + schema + "\nCOMMIT;"
        )


if __name__ == "__main__":
    initialize_database()

    print("DeepDive database initialized.")
    print(f"Database: {get_database_path()}")

