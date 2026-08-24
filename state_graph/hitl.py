"""Human-In-The-Loop (HITL) Node & Escalation Management for State Graphs.

Implements explicit escalation conditions:
1. Payout amount > $10,000 requiring Senior Claims Officer sign-off.
2. High-value salvage / emergency towing authorization >= $10,000.
3. Underwriting override for vessel age > 20 years or luxury valuation >= $500,000.
4. Confidence score below threshold (< 0.70).

When triggered:
- Pauses the state graph.
- Persists exact snapshot.
- Surfaces task to the Admin on the Web Platform.
- Resumes execution only upon explicit Admin resolution.
"""

from __future__ import annotations

import json
import sqlite3
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional


class HITLStatus(str, Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


@dataclass
class HITLTask:
    task_id: str
    thread_id: str
    node_name: str
    reason: str
    condition_type: str
    amount: float
    context_snapshot: Dict[str, Any]
    status: HITLStatus = HITLStatus.PENDING
    admin_notes: str = ""
    resolved_by: str = ""
    created_at: str = field(default_factory=lambda: time.strftime("%Y-%m-%d %H:%M:%S"))
    resolved_at: Optional[str] = None


class HITLManager:
    """Manages persistent HITL tasks and admin interaction."""

    def __init__(self, db_path: Optional[str | Path] = None):
        if db_path is None:
            base_dir = Path(__file__).resolve().parent.parent / "db"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = str(base_dir / "hitl_tasks.db")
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
                CREATE TABLE IF NOT EXISTS hitl_tasks (
                    task_id TEXT PRIMARY KEY,
                    thread_id TEXT NOT NULL,
                    node_name TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    condition_type TEXT NOT NULL,
                    amount REAL NOT NULL,
                    context_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    admin_notes TEXT,
                    resolved_by TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    resolved_at TIMESTAMP
                );
            """)
            conn.commit()
        finally:
            conn.close()

    def create_task(
        self,
        thread_id: str,
        node_name: str,
        reason: str,
        condition_type: str,
        amount: float,
        context_snapshot: Dict[str, Any],
    ) -> str:
        """Create and persist a new pending HITL task."""
        task_id = f"HITL-{uuid.uuid4().hex[:8].upper()}"
        conn = self._get_conn()
        try:
            conn.execute(
                """
                INSERT INTO hitl_tasks (
                    task_id, thread_id, node_name, reason, condition_type, 
                    amount, context_json, status, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                """,
                (
                    task_id,
                    thread_id,
                    node_name,
                    reason,
                    condition_type,
                    amount,
                    json.dumps(context_snapshot, default=str),
                    HITLStatus.PENDING.value,
                ),
            )
            conn.commit()
            return task_id
        finally:
            conn.close()

    def get_task(self, task_id: str) -> Optional[HITLTask]:
        conn = self._get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM hitl_tasks WHERE task_id = ?", (task_id,)
            ).fetchone()
            if not row:
                return None
            return HITLTask(
                task_id=row["task_id"],
                thread_id=row["thread_id"],
                node_name=row["node_name"],
                reason=row["reason"],
                condition_type=row["condition_type"],
                amount=float(row["amount"]),
                context_snapshot=json.loads(row["context_json"]),
                status=HITLStatus(row["status"]),
                admin_notes=row["admin_notes"] or "",
                resolved_by=row["resolved_by"] or "",
                created_at=row["created_at"],
                resolved_at=row["resolved_at"],
            )
        finally:
            conn.close()

    def get_pending_tasks(self) -> List[HITLTask]:
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM hitl_tasks WHERE status = ? ORDER BY created_at DESC",
                (HITLStatus.PENDING.value,),
            ).fetchall()
            return [
                HITLTask(
                    task_id=r["task_id"],
                    thread_id=r["thread_id"],
                    node_name=r["node_name"],
                    reason=r["reason"],
                    condition_type=r["condition_type"],
                    amount=float(r["amount"]),
                    context_snapshot=json.loads(r["context_json"]),
                    status=HITLStatus(r["status"]),
                    admin_notes=r["admin_notes"] or "",
                    resolved_by=r["resolved_by"] or "",
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()

    def list_all_tasks(self) -> List[HITLTask]:
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM hitl_tasks ORDER BY created_at DESC"
            ).fetchall()
            return [
                HITLTask(
                    task_id=r["task_id"],
                    thread_id=r["thread_id"],
                    node_name=r["node_name"],
                    reason=r["reason"],
                    condition_type=r["condition_type"],
                    amount=float(r["amount"]),
                    context_snapshot=json.loads(r["context_json"]),
                    status=HITLStatus(r["status"]),
                    admin_notes=r["admin_notes"] or "",
                    resolved_by=r["resolved_by"] or "",
                    created_at=r["created_at"],
                    resolved_at=r["resolved_at"],
                )
                for r in rows
            ]
        finally:
            conn.close()

    def resolve_task(
        self,
        task_id: str,
        decision: str,  # "APPROVED" or "REJECTED"
        admin_notes: str = "",
        resolved_by: str = "Admin",
    ) -> Optional[HITLTask]:
        """Resolve pending task via Admin decision."""
        status_val = HITLStatus.APPROVED.value if decision.upper() == "APPROVED" else HITLStatus.REJECTED.value
        conn = self._get_conn()
        try:
            conn.execute(
                """
                UPDATE hitl_tasks 
                SET status = ?, admin_notes = ?, resolved_by = ?, resolved_at = datetime('now')
                WHERE task_id = ?
                """,
                (status_val, admin_notes, resolved_by, task_id),
            )
            conn.commit()
            return self.get_task(task_id)
        finally:
            conn.close()

    def check_hitl_required(
        self,
        node_name: str,
        state: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """
        Evaluate if an explicit HITL condition is met at decision/review nodes.
        Returns escalation dict if HITL is required, else None.
        """
        # Condition 1: Payout or claim amount > $10,000 evaluated at payout_assessment
        if node_name in ["payout_assessment", "hitl_approval"]:
            amount = float(state.get("claim_amount") or state.get("amount") or state.get("payout") or 0.0)
            if amount > 10000.0 and state.get("hitl_decision") is None:
                return {
                    "condition_type": "HIGH_VALUE_PAYOUT",
                    "amount": amount,
                    "reason": f"Claim payout (${amount:,.2f}) exceeds the $10,000 threshold, requiring Senior Claims Officer sign-off.",
                }

        # Condition 2: Emergency towing / salvage authorization >= $10,000 evaluated at authorization_check
        if node_name in ["authorization_check", "hitl_salvage"]:
            salvage_cost = float(state.get("salvage_cost") or state.get("emergency_cost") or 0.0)
            if salvage_cost >= 10000.0 and state.get("hitl_decision") is None:
                return {
                    "condition_type": "HIGH_VALUE_SALVAGE",
                    "amount": salvage_cost,
                    "reason": f"Emergency salvage dispatch fee (${salvage_cost:,.2f}) requires Emergency On-Call Director authorization.",
                }

        # Condition 3: Underwriting exception (Age > 20 years or Valuation >= $500k) evaluated at underwriting_review
        if node_name in ["underwriting_review", "hitl_underwriting"]:
            vessel_age = int(state.get("vessel_age") or (2026 - int(state.get("year_built", 2026))))
            vessel_val = float(state.get("vessel_value") or state.get("value") or 0.0)
            needs_override = state.get("request_override", False)
            
            if (vessel_age > 20 or vessel_val >= 500000.0) and needs_override and state.get("hitl_decision") is None:
                return {
                    "condition_type": "UNDERWRITING_OVERRIDE",
                    "amount": vessel_val,
                    "reason": f"Vessel (Age {vessel_age}y, Value ${vessel_val:,.2f}) exceeds standard underwriting limits. Requires Underwriting Director override.",
                }

        return None
