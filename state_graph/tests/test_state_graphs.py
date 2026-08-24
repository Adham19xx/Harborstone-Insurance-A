"""Comprehensive Unit & Integration Test Suite for State Graphs.

Verifies:
1. Graph 1: Multi-Party Claim Investigation (Task Decomposition + RAG + Cycles + HITL > $10k).
2. Graph 2: Fleet Endorsement Appeal (Tree of Thoughts + Constrained ReAct + Underwriting HITL).
3. Graph 3: Emergency Salvage (LATS + Grounded Acuity + Constrained ReAct + Salvage HITL >= $10k).
4. Durable Checkpointing after every node transition.
5. Failure Ticket Isolation and recovery from mid-node checkpoint.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path
import pytest

from state_graph.checkpointing import StateCheckpointer
from state_graph.hitl_sqlite import HITLManager, HITLStatus
from state_graph.ticket_system import TicketManager, TicketStatus
from state_graph.engine import GraphStatus, END
from state_graph.claim_graph import create_claim_investigation_graph
from state_graph.endorsement_graph import create_endorsement_appeal_graph
from state_graph.salvage_graph import create_emergency_salvage_graph


@pytest.fixture
def temp_environment():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        chk_db = Path(tmpdir) / "checkpoints.db"
        hitl_db = Path(tmpdir) / "hitl.db"
        tck_db = Path(tmpdir) / "tickets.db"

        checkpointer = StateCheckpointer(db_path=chk_db)
        hitl_mgr = HITLManager(db_path=hitl_db)
        tck_mgr = TicketManager(db_path=tck_db)

        yield {
            "checkpointer": checkpointer,
            "hitl_manager": hitl_mgr,
            "ticket_manager": tck_mgr,
            "tmpdir": tmpdir,
        }


# ===========================================================================
# 1. Tests for Graph 1: Claim Investigation (Decomposition + RAG + Cycle + HITL)
# ===========================================================================

def test_claim_graph_standard_approval(temp_environment):
    """Test claim <= $10k runs to completion without HITL pause."""
    env = temp_environment
    graph = create_claim_investigation_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "claim_id": 2,
        "amount": 4500.0,
        "description": "Engine turbo failure after rough seas",
        "has_survey_report": True,
        "survey_complete": True,
    }

    result = graph.run(initial_state, thread_id="CLAIM-STD-01")

    assert result.status == GraphStatus.COMPLETED
    assert "decompose_claim" in result.executed_nodes
    assert "rag_policy_retrieval" in result.executed_nodes
    assert "surveyor_coordination" in result.executed_nodes
    assert result.state["policy_verified"] is True
    assert result.state["final_verdict"] == "SETTLED_AND_PAID"

    # Verify Checkpoints were saved after every step
    history = env["checkpointer"].list_history("CLAIM-STD-01")
    assert len(history) >= 4


def test_claim_graph_cycle_on_incomplete_survey(temp_environment):
    """Test graph loops back in surveyor_coordination when survey is incomplete."""
    env = temp_environment
    graph = create_claim_investigation_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "claim_id": 7,
        "amount": 8000.0,
        "description": "Deck flooding damage",
        "has_survey_report": True,
        "survey_complete": False,  # Triggers cycle loop
    }

    result = graph.run(initial_state, thread_id="CLAIM-CYCLE-01")
    assert result.status == GraphStatus.COMPLETED
    assert result.state["survey_attempts"] >= 2


def test_claim_graph_hitl_pause_and_admin_resume(temp_environment):
    """Test claim > $10k pauses for HITL and resumes on Admin approval."""
    env = temp_environment
    graph = create_claim_investigation_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "claim_id": 3,
        "amount": 38000.0,  # > $10k triggers HITL
        "description": "Collision with submerged debris",
        "has_survey_report": True,
        "survey_complete": True,
    }

    # Run 1: Must pause at payout_assessment
    result1 = graph.run(initial_state, thread_id="CLAIM-HITL-01")
    assert result1.status == GraphStatus.PAUSED_FOR_HITL
    assert result1.hitl_task_id is not None

    # Verify task exists in HITLManager
    task = env["hitl_manager"].get_task(result1.hitl_task_id)
    assert task is not None
    assert task.amount == 38000.0
    assert task.status == HITLStatus.PENDING

    # Simulate Admin approving via Platform UI
    env["hitl_manager"].resolve_task(
        task_id=result1.hitl_task_id,
        decision="APPROVED",
        admin_notes="Approved after reviewing certified surveyor photos",
        resolved_by="Senior Claims Officer",
    )

    # Resume graph execution with Admin decision
    result2 = graph.resume("CLAIM-HITL-01", state_patch={"hitl_decision": "APPROVED"})
    assert result2.status == GraphStatus.COMPLETED
    assert result2.state["final_verdict"] == "SETTLED_AND_PAID"


# ===========================================================================
# 2. Tests for Graph 2: Fleet Endorsement Appeal (ToT + Constrained ReAct + Override HITL)
# ===========================================================================

def test_endorsement_graph_tot_and_react(temp_environment):
    """Test vessel with age > 20 triggers ToT search, executes ReAct tools, and pauses for Director override."""
    env = temp_environment
    graph = create_endorsement_appeal_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "vessel_name": "Aegean Heritage",
        "vessel_type": "Yacht",
        "year_built": 2001,  # Age 25 > 20 -> Triggers ToT appeal
        "value": 750000.0,
        "current_premium": 4200.0,
    }

    # Run 1: Triggers ToT, executes ReAct, and pauses for Underwriting Director override
    result1 = graph.run(initial_state, thread_id="ENDORSE-01")
    assert result1.status == GraphStatus.PAUSED_FOR_HITL
    assert "tot_appeal_search" in result1.executed_nodes
    assert "constrained_react" in result1.executed_nodes
    assert len(result1.state["tot_candidates"]) == 3
    assert result1.state["additional_premium"] > 0

    # Admin approves override
    env["hitl_manager"].resolve_task(
        task_id=result1.hitl_task_id,  # type: ignore
        decision="APPROVED",
        admin_notes="Approved with condition report requirement",
        resolved_by="Underwriting Director",
    )

    # Resume graph
    result2 = graph.resume("ENDORSE-01", state_patch={"hitl_decision": "APPROVED"})
    assert result2.status == GraphStatus.COMPLETED
    assert result2.state["endorsement_status"] == "POLICY_ENDORSED"


# ===========================================================================
# 3. Tests for Graph 3: Emergency Salvage (LATS + Acuity + ReAct + HITL)
# ===========================================================================

def test_emergency_salvage_lats_and_hitl(temp_environment):
    """Test emergency distress triggers LATS acuity search, executes ReAct, and pauses on high salvage fee."""
    env = temp_environment
    graph = create_emergency_salvage_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "vessel_name": "Silver Marlin",
        "distress_type": "Hull Breach & Generator Fire",
        "coordinates": "25.6811 N, 80.1204 W",
        "passengers_onboard": 4,
        "wind_speed_knots": 38,
        "salvage_fee": 32000.0,  # >= $10k triggers HITL
    }

    # Run 1: Explores trajectories via LATS and pauses for salvage authorization
    result1 = graph.run(initial_state, thread_id="SALVAGE-01")
    assert result1.status == GraphStatus.PAUSED_FOR_HITL
    assert result1.state["urgency_level"] == "CRITICAL_MAYDAY"
    assert result1.state["lats_explored_trajectories"] == 3

    # Admin signs off on salvage dispatch
    env["hitl_manager"].resolve_task(
        task_id=result1.hitl_task_id,  # type: ignore
        decision="APPROVED",
        admin_notes="Authorized immediate dispatch of heavy salvage tug",
        resolved_by="Emergency Salvage Director",
    )

    # Resume graph
    result2 = graph.resume("SALVAGE-01", state_patch={"hitl_decision": "APPROVED"})
    assert result2.status == GraphStatus.COMPLETED
    assert result2.state["dispatch_status"] == "TUG_EN_ROUTE"


# ===========================================================================
# 4. Failure Ticket System & Mid-Node Crash Recovery
# ===========================================================================

def test_failure_ticket_creation_and_resume(temp_environment):
    """Test unexpected mid-node exception is trapped, opens a ticket, and resumes from checkpoint once resolved."""
    env = temp_environment
    graph = create_claim_investigation_graph(
        checkpointer=env["checkpointer"],
        hitl_manager=env["hitl_manager"],
        ticket_manager=env["ticket_manager"],
    )

    initial_state = {
        "claim_id": 9,
        "amount": 5000.0,
        "description": "Propeller shaft broken",
        "simulate_surveyor_api_crash": True,  # Simulates mid-node network crash
    }

    # Run 1: Fails mid-node -> Must open FailureTicket
    result1 = graph.run(initial_state, thread_id="FAIL-RECOVER-01")
    assert result1.status == GraphStatus.FAILED_TICKET_OPENED
    assert result1.ticket_id is not None

    # Inspect open ticket in TicketManager
    ticket = env["ticket_manager"].get_ticket(result1.ticket_id)
    assert ticket is not None
    assert ticket.status == TicketStatus.OPEN
    assert "ConnectionError" in ticket.error_type

    # Admin investigates & resolves ticket
    env["ticket_manager"].resolve_ticket(
        ticket_id=result1.ticket_id,
        resolution_notes="API connection restored and reconfigured endpoint.",
        resolved_by="DevOps Admin",
    )

    # Resume execution from checkpoint with fixed state (simulate_surveyor_api_crash = False)
    result2 = graph.resume(
        "FAIL-RECOVER-01",
        state_patch={
            "simulate_surveyor_api_crash": False,
            "has_survey_report": True,
            "survey_complete": True,
        },
    )

    assert result2.status == GraphStatus.COMPLETED
    assert result2.state["final_verdict"] == "SETTLED_AND_PAID"
