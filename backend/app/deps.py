"""Shared FastAPI dependencies."""
from __future__ import annotations

import sqlite3
from typing import Annotated, Iterator

from fastapi import Depends

from . import db


def get_db() -> Iterator[sqlite3.Connection]:
    conn = db.connect()
    try:
        yield conn
    finally:
        conn.close()


Db = Annotated[sqlite3.Connection, Depends(get_db)]
