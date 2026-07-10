from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from ibkr_bot.models import PositionState


class SQLiteStore:
    def __init__(self, path: str):
        self.path = path
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path)

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                create table if not exists position_state (
                    id integer primary key check (id = 1),
                    payload text not null
                )
                """
            )
            conn.execute(
                """
                create table if not exists event_log (
                    id integer primary key autoincrement,
                    event_type text not null,
                    payload text not null,
                    created_at text not null default current_timestamp
                )
                """
            )

    def save_position(self, state: PositionState) -> None:
        payload = json.dumps(asdict(state), sort_keys=True)
        with self._connect() as conn:
            conn.execute(
                """
                insert into position_state (id, payload)
                values (1, ?)
                on conflict(id) do update set payload = excluded.payload
                """,
                (payload,),
            )

    def load_position(self) -> Optional[PositionState]:
        with self._connect() as conn:
            row = conn.execute("select payload from position_state where id = 1").fetchone()
        if row is None:
            return None
        return PositionState(**json.loads(row[0]))

    def record_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "insert into event_log (event_type, payload) values (?, ?)",
                (event_type, json.dumps(payload, sort_keys=True)),
            )

    def list_events(self) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "select event_type, payload, created_at from event_log order by id"
            ).fetchall()
        return [
            {
                "event_type": event_type,
                "payload": json.loads(payload),
                "created_at": created_at,
            }
            for event_type, payload, created_at in rows
        ]
