"""Failure Ticket & Recovery System for State Graphs.

Provides a clean way to handle unplanned mid-node failures:
- Catches runtime exceptions (tool timeouts, schema validation failures, malformed model outputs).
- Persists exact checkpoint at point of failure.
- Surfaces an inspectable Failure Ticket on the Web Platform with real status (OPEN, INVESTIGATING, RESOLVED).
- Enables the Admin to resolve the ticket, update parameters/data if needed, and resume the graph run from that exact checkpoint without restarting from scratch.
"""

from __future__ import annotations

import json
import sqlite3
import time
import traceback
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class TicketStatus(str, Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"


@dataclass
class FailureTicket:
    ticket_id: str
    thread_id: str
    node_name: str
    error_type: str
    error_message: str
    stack_trace: str
    checkpoint_step: int
    state_snapshot: Dict[str, Any]
    status: TicketStatus = TicketStatus.OPEN
    resolution_notes: str = ""
    resolved_by: str = ""
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))
    resolved_at: Optional[str] = None


class TicketManager:
    """Manages failure tickets, diagnostics, and recovery checkpoints."""

    def __init__(self, db_path: Optional[str | Path] = None):
        if db_path is None:
            base_dir = Path(__file__).resolve().parent.parent / "db"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = str(base_dir / "failure_tickets.db")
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
                CREATE TABLE IF NOT EXISTS failure_tickets (
                    ticket_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    node_name TEXT NOT NULL,
                    error_type TEXT NOT NULL,
                    error_message TEXT NOT NULL,
                    stack_trace TEXT NOT NULL,
                    checkpoint_step INTEGER NOT NULL,
                    state_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    resolution_notes TEXT,
                    resolved_by TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    resolved_at TIMESTAMP
                );
            """)
            conn.commit()
        finally:
            conn.close()

    def create_ticket(
        self,
        thread_id: str,
        node_name: str,
        error: Exception,
        checkpoint_step: int,
        state_snapshot: Dict[str, Any],
    ) -> FailureTicket:
        """Create and persist a new failure ticket when a node crashes."""
        ticket_id = f"TCK-{uuid.uuid4().hex[:8].upper()}"
        error_type = type(error).__name__
        error_msg = str(error)
        st = traceback.format_exc()

        conn = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO failure_tickets (
                    ticket_id, thread_id, node_name, error_type, error_message,
                    stack_trace, checkpoint_step, state_json, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    ticket_id,
                    thread_id,
                    node_name,
                    error_type,
                    error_msg,
                    st,
                    checkpoint_step,
                    json.dumps(state_snapshot, default=str),
                    TicketStatus.OPEN.value,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        return self.get_ticket(ticket_id)  # type: ignore

    def get_ticket(self, ticket_id: str) -> Optional[FailureTicket]:
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM failure_tickets WHERE ticket_id = ?", (ticket_id,)
            ).fetchone()
            if not row:
                return None
            return FailureTicket(
                ticket_id=row["ticket_id"],
                thread_id=row["thread_id"],
                node_name=row["node_name"],
                error_type=row["error_type"],
                error_message=row["error_message"],
                stack_trace=row["stack_trace"],
                checkpoint_step=int(row["checkpoint_step"]),
                state_snapshot=json.loads(row["state_json"]),
                status=TicketStatus(row["status"]),
                resolution_notes=row["resolution_notes"] or "",
                resolved_by=row["resolved_by"] or "",
                created_at=row["created_at"],
                resolved_at=row["resolved_at"],
            )
        finally:
            conn.close()

    def get_open_tickets(self) -> List[FailureTicket]:
        conn = self._get_conn()
        try:
            rows = conn.execute(
                """
                SELECT * FROM failure_tickets 
                WHERE status IN (?, ?) 
                ORDER BY created_at DESC
                """,
                (TicketStatus.OPEN.value, TicketStatus.INVESTIGATING.value),
            ).fetchall()
            return [
                FailureTicket(
                    ticket_id=r["ticket_id"],
                    thread_id=r["thread_id"],
                    node_name=r["node_name"],
                    error_type=r["error_type"],
                    error_message=r["error_message"],
                    stack_trace=r["stack_trace"],
                    checkpoint_step=int(r["checkpoint_step"]),
                    state_snapshot=json.loads(r["state_json"]),
                    status=TicketStatus(r["status"]),
                    resolution_notes=r["resolution_notes"] or "",
                    resolved_by=r["resolved_by"] or "",
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()

    def list_all_tickets(self) -> List[FailureTicket]:
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM failure_tickets ORDER BY created_at DESC"
            ).fetchall()
            return [
                FailureTicket(
                    ticket_id=r["ticket_id"],
                    thread_id=r["thread_id"],
                    node_name=r["node_name"],
                    error_type=r["error_type"],
                    error_message=r["error_message"],
                    stack_trace=r["stack_trace"],
                    checkpoint_step=int(r["checkpoint_step"]),
                    state_snapshot=json.loads(r["state_json"]),
                    status=TicketStatus(r["status"]),
                    resolution_notes=r["resolution_notes"] or "",
                    resolved_by=r["resolved_by"] or "",
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()

    def update_status(self, ticket_id: str, status: TicketStatus) -> bool:
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE failure_tickets SET status = ? WHERE ticket_id = ?",
                (status.value, ticket_id),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def resolve_ticket(
        self,
        ticket_id: str,
        resolution_notes: str,
        resolved_by: str = "Admin",
    ) -> Optional[FailureTicket]:
        """Mark ticket as resolved with resolution notes."""
        conn = self._get_conn()
        try:
            conn.execute(
                """
                UPDATE failure_tickets 
                SET status = ?, resolution_notes = ?, resolved_by = ?, resolved_at = datetime('now')
                WHERE ticket_id = ?
                """,
                (TicketStatus.RESOLVED.value, resolution_notes, resolved_by, ticket_id),
            )
            conn.commit()
            return self.get_ticket(ticket_id)
        finally:
            conn.close()
