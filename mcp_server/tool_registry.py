"""Dynamic MCP Tool Registry & Agent Tool Policy Manager.

Supports runtime tool registration, de-registration, and per-agent tool enablement
driven directly from the Platform Admin Surface without redeploying the server.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


class ToolRegistry:
    """Manages active tool whitelist per agent and dynamic registration."""

    def __init__(self, db_path: Optional[str | Path] = None):
        if db_path is None:
            base_dir = Path(__file__).resolve().parent.parent / "db"
            base_dir.mkdir(parents=True, exist_ok=True)
            self.db_path = str(base_dir / "tool_registry.db")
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
                CREATE TABLE IF NOT EXISTS agent_tools (
                    agent_id TEXT NOT NULL,
                    tool_name TEXT NOT NULL,
                    description TEXT,
                    is_enabled INTEGER DEFAULT 1,
                    category TEXT DEFAULT 'standard',
                    PRIMARY KEY (agent_id, tool_name)
                );
            """)
            conn.commit()

            # Seed default agent-tool mappings if empty
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as c FROM agent_tools")
            if cursor.fetchone()["c"] == 0:
                self._seed_default_tools(conn)
        finally:
            conn.close()

    def _seed_default_tools(self, conn: sqlite3.Connection) -> None:
        default_tools = [
            # Claim Agent
            ("claim_agent", "audit_high_risk_policies", "Audit policies exceeding safety thresholds", 1, "audit"),
            ("claim_agent", "approve_claim", "Approve claim payout with role check and elicitation", 1, "claims"),
            ("claim_agent", "switch_user_role", "Switch user role and trigger tool change notifications", 1, "auth"),
            ("claim_agent", "get_customer_policies", "Look up customer policies in DB", 1, "read"),
            
            # Endorsement / Underwriting Agent
            ("endorsement_agent", "check_vessel_eligibility", "Check vessel age, type and value rules", 1, "underwriting"),
            ("endorsement_agent", "estimate_policy_premium_change", "Estimate premium surcharge for endorsement", 1, "actuarial"),
            ("endorsement_agent", "get_policy_update_requirements", "Get required document checklist", 1, "compliance"),
            ("endorsement_agent", "get_vessel", "Get vessel specs and registration record", 1, "read"),

            # Emergency Salvage Agent
            ("salvage_agent", "dispatch_coast_guard_liaison", "Send automated distress notice to USCG Sector", 1, "emergency"),
            ("salvage_agent", "reserve_emergency_tow", "Reserve commercial salvage tugboat", 1, "emergency"),
            ("salvage_agent", "log_marine_casualty_incident", "Log casualty record to database", 1, "compliance"),

            # Planning Agent
            ("planning_agent", "get_customer_policies", "Look up customer policies in DB", 1, "read"),
            ("planning_agent", "get_vessel", "Get vessel specs and registration record", 1, "read"),
            ("planning_agent", "check_vessel_eligibility", "Check vessel age, type and value rules", 1, "underwriting"),
            ("planning_agent", "estimate_policy_premium_change", "Estimate premium surcharge", 1, "actuarial"),

            # RAG Agent
            ("rag_agent", "query_marine_policy_rag", "Dense & BM25 search over marine insurance clauses", 1, "rag"),
            ("rag_agent", "get_marine_hull_terms", "Read marine hull terms resource", 1, "resource"),
        ]

        for agent, tool, desc, en, cat in default_tools:
            conn.execute(
                """
                INSERT OR IGNORE INTO agent_tools (agent_id, tool_name, description, is_enabled, category)
                VALUES (?, ?, ?, ?, ?)
                """,
                (agent, tool, desc, en, cat),
            )
        conn.commit()

    def get_agent_tools(self, agent_id: str) -> List[Dict[str, Any]]:
        """Get all registered tools for an agent with enabled status."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM agent_tools WHERE agent_id = ? ORDER BY tool_name ASC",
                (agent_id,),
            ).fetchall()
            return [
                {
                    "agent_id": r["agent_id"],
                    "tool_name": r["tool_name"],
                    "description": r["description"],
                    "is_enabled": bool(r["is_enabled"]),
                    "category": r["category"],
                }
                for r in rows
            ]
        finally:
            conn.close()

    def get_active_tools(self, agent_id: str) -> List[str]:
        """Return only active tool names for this agent."""
        conn = self._get_conn()
        try:
            rows = conn.execute(
                "SELECT tool_name FROM agent_tools WHERE agent_id = ? AND is_enabled = 1",
                (agent_id,),
            ).fetchall()
            return [r["tool_name"] for r in rows]
        finally:
            conn.close()

    def list_all_agents(self) -> List[str]:
        conn = self._get_conn()
        try:
            rows = conn.execute("SELECT DISTINCT agent_id FROM agent_tools").fetchall()
            return [r["agent_id"] for r in rows]
        finally:
            conn.close()

    def toggle_tool(self, agent_id: str, tool_name: str, enable: bool) -> bool:
        """Enable or disable a tool for a specific agent at runtime."""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE agent_tools SET is_enabled = ? WHERE agent_id = ? AND tool_name = ?",
                (1 if enable else 0, agent_id, tool_name),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()

    def register_tool(
        self,
        agent_id: str,
        tool_name: str,
        description: str = "",
        category: str = "custom",
    ) -> bool:
        """Register a new tool for an agent at runtime."""
        conn = self._get_conn()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO agent_tools (agent_id, tool_name, description, is_enabled, category)
                VALUES (?, ?, ?, 1, ?)
                """,
                (agent_id, tool_name, description, category),
            )
            conn.commit()
            return True
        finally:
            conn.close()

    def unregister_tool(self, agent_id: str, tool_name: str) -> bool:
        """Remove a tool from an agent at runtime."""
        conn = self._get_conn()
        try:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM agent_tools WHERE agent_id = ? AND tool_name = ?",
                (agent_id, tool_name),
            )
            conn.commit()
            return cursor.rowcount > 0
        finally:
            conn.close()
