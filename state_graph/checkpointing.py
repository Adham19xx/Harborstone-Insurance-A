"""Durable SQLite Checkpointer for State Graph Persistence and Recovery.

Guarantees crash-and-resume capability:
- Saves full graph state after every node transition.
- Recovers the exact state at any step without re-executing earlier nodes.
- Survives total process restart.
"""

from __future__ import annotations

import json
import os
import sqlite3
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class StateCheckpointer:
    """Durable SQLite-backed state checkpointer."""

    def __init__(self, db_path: Optional[str | Path] = None):
        if db_path is None:
            base_dir = Path(__file__).resolve().parent.parent / "db"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = str(base_dir / "checkpoints.db")
        else:
            self.db_path = str(db_path)
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        self._init_db()

    def _get_conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        conn = self._get_conn()
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    checkpoint_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    thread_id TEXT NOT NULL,
                    step_index INTEGER NOT NULL,
                    node_name TEXT NOT NULL,
                    state_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_checkpoints_thread 
                ON checkpoints(thread_id, step_index);
            """)
            conn.commit()
        finally:
            conn.close()

    def save(
        self,
        thread_id: str,
        step_index: int,
        node_name: str,
        state: Dict[str, Any],
        status: str = "IN_PROGRESS",
    ) -> int:
        """Persist state after a node transition."""
        state_json = json.dumps(state, default=str)
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO checkpoints (thread_id, step_index, node_name, state_json, status)
                VALUES (?, ?, ?, ?, ?)
                """,
                (thread_id, step_index, node_name, state_json, status),
            )
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()

    def get_latest(self, thread_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve the most recent checkpoint for a given thread."""
        conn = self._get_conn()
        try:
            row = conn.execute(
                """
                SELECT checkpoint_id, thread_id, step_index, node_name, state_json, status, created_at
                FROM checkpoints
                WHERE thread_id = ?
                ORDER BY step_index DESC, checkpoint_id DESC
                LIMIT 1
                """,
                (thread_id,),
            ).fetchone()
            if not row:
                return None
            return {
                "checkpoint_id": row["checkpoint_id"],
                "thread_id": row["thread_id"],
                "step_index": row["step_index"],
                "node_name": row["node_name"],
                "state": json.loads(row["state_json"]),
                "status": row["status"],
                "created_at": row["created_at"],
            }
        finally:
            conn.close()

    def get_step(self, thread_id: str, step_index: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific step's checkpoint for time-travel or auditing."""
        conn = self._get_conn()
        try:
            row = conn.execute(
                """
                SELECT checkpoint_id, thread_id, step_index, node_name, state_json, status, created_at
                FROM checkpoints
                WHERE thread_id = ? AND step_index = ?
                ORDER BY checkpoint_id DESC
                LIMIT 1
                """,
                (thread_id, step_index),
            ).fetchone()
            if not row:
                return None
            return {
                "checkpoint_id": row["checkpoint_id"],
                "thread_id": row["thread_id"],
                "step_index": row["step_index"],
                "node_name": row["node_name"],
                "state": json.loads(row["state_json"]),
                "status": row["status"],
                "created_at": row["created_at"],
            }
        finally:
            conn.close()

    def list_history(self, thread_id: str) -> List[Dict[str, Any]]:
        """List all checkpoint transitions for a thread in chronological order."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT checkpoint_id, thread_id, step_index, node_name, state_json, status, created_at
                FROM checkpoints
                WHERE thread_id = ?
                ORDER BY step_index ASC, checkpoint_id ASC
                """,
                (thread_id,),
            ).fetchall()
            return [
                {
                    "checkpoint_id": r["checkpoint_id"],
                    "thread_id": r["thread_id"],
                    "step_index": r["step_index"],
                    "node_name": r["node_name"],
                    "state": json.loads(r["state_json"]),
                    "status": r["status"],
                    "created_at": r["created_at"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def list_all_threads(self) -> List[Dict[str, Any]]:
        """List summary of all persisted threads."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT thread_id, MAX(step_index) as max_step, status, node_name, MAX(created_at) as updated_at, COUNT(*) as total_steps
                FROM checkpoints
                GROUP BY thread_id
                ORDER BY updated_at DESC
                """
            ).fetchall()
            return [
                {
                    "thread_id": r["thread_id"],
                    "current_step": r["max_step"],
                    "status": r["status"],
                    "current_node": r["node_name"],
                    "updated_at": r["updated_at"],
                    "total_steps": r["total_steps"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def clear(self, thread_id: Optional[str] = None) -> None:
        """Clear checkpoints for testing."""
        conn = self._get_conn()
        try:
            if thread_id:
                conn.execute("DELETE FROM checkpoints WHERE thread_id = ?", (thread_id,))
            else:
                conn.execute("DELETE FROM checkpoints")
            conn.commit()
        finally:
            conn.close()
