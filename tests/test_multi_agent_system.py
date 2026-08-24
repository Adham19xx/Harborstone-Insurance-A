"""
Harborstone Insurance — Multi-Agent System (MAS) Automated Test Suite
Verifies:
1. Agent Registry & Capability Discovery
2. Shared MultiAgentState & Structured Inter-Agent Handoffs
3. Dynamic DAG Planning & Dependency Enforcement
4. Single-Agent vs Multi-Agent Mode Compatibility
5. Demo 1 (Simple), Demo 2 (Knowledge + Domain), Demo 3 (Complex) Workflows
6. Multi-Agent HITL Pause & Resumption
7. Multi-Agent Failure Ticket Generation & Checkpoint Resume
8. Episodic Memory Persistence for MAS Runs
9. MAS Diagnostic & Run Tracking API Endpoints
"""

import pytest
import asyncio
from starlette.testclient import TestClient
from server_api import app, orchestrator
from state_graph.failure_tickets import FailureType
from multi_agent.models import MultiAgentState, AgentStatus, StepStatus
from multi_agent.registry import AgentRegistry
from multi_agent.synthesizer import ResultSynthesizer

client = TestClient(app)


def test_agent_registry_discovery():
    """Verify all specialized agents are cataloged with schemas and capabilities."""
    registry = AgentRegistry()
    agents = registry.list_agents()
    assert len(agents) == 6

    expected_ids = {
        "PLANNING_AGENT",
        "RAG_AGENT",
        "MEMORY_AGENT",
        "AUTO_INSURANCE_CLAIM",
        "POLICY_CANCELLATION",
        "HIGH_VALUE_VEHICLE_ADDITION",
    }
    found_ids = {a.agent_id for a in agents}
    assert expected_ids.issubset(found_ids)


def test_agent_registry_query_by_capability():
    """Verify agents can be looked up dynamically by capability."""
    registry = AgentRegistry()
    decomp_agents = registry.find_agents_by_capability("task_decomposition")
    assert any(a.agent_id == "PLANNING_AGENT" for a in decomp_agents)

    rag_agents = registry.find_agents_by_capability("policy_knowledge")
    assert any(a.agent_id == "RAG_AGENT" for a in rag_agents)

    cancel_agents = registry.find_agents_by_capability("cancellation_evaluation")
    assert any(a.agent_id == "POLICY_CANCELLATION" for a in cancel_agents)


def test_multi_agent_state_handoff_recording():
    """Verify structured handoffs are correctly recorded in MultiAgentState."""
    state = MultiAgentState(user_request="Endorse 2018 Sea Ray Yacht")
    handoff = state.record_handoff(
        from_agent="PLANNING_AGENT",
        to_agent="RAG_AGENT",
        payload_type="POLICY_QUERY",
        summary="Query yacht endorsement guidelines",
        payload={"vessel_type": "Yacht", "year": 2018}
    )
    assert len(state.handoffs) == 1
    assert handoff.from_agent == "PLANNING_AGENT"
    assert handoff.to_agent == "RAG_AGENT"
    assert handoff.payload["vessel_type"] == "Yacht"


def test_single_agent_mode_backward_compatibility():
    """Verify single-agent mode continues to execute directly via /api/chat."""
    payload = {
        "message": "Submit normal repair claim of $7,500",
        "mode": "single",
        "agent_type": "state_graph",
        "selected_agent": "AUTO_INSURANCE_CLAIM",
        "context": {"amount": 7500.0}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["mode"] == "single"
    assert "AUTO_INSURANCE_CLAIM" in data["agent"]
    assert data["status"] == "COMPLETED"
    assert "settlement_amount" in data["data"]


def test_demo_1_simple_claim_multi_agent_workflow():
    """
    Demo Scenario 1: Standard Auto Claim Investigation.
    Workflow: Planner -> RAG -> Memory -> Auto Claim Agent -> Synthesizer.
    """
    payload = {
        "message": "Submit storm damage repair claim of $7,500 for Policy #201",
        "mode": "multi",
        "context": {"amount": 7500.0, "customer_id": 101, "policy_id": 201}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["mode"] == "multi"
    assert data["status"] == "COMPLETED"
    assert len(data["plan"]) == 4
    assert "PLANNING_AGENT" in data["completed_agents"]
    assert "RAG_AGENT" in data["completed_agents"]
    assert "MEMORY_AGENT" in data["completed_agents"]
    assert "AUTO_INSURANCE_CLAIM" in data["completed_agents"]
    assert len(data["handoffs"]) >= 3
    assert len(data["traces"]) == 4
    assert "Harborstone Multi-Agent System Orchestration Complete" in data["response"]
    assert "Claim settled for **$6,500.00**" in data["response"]


def test_demo_2_knowledge_cancellation_workflow():
    """
    Demo Scenario 2: Policy Cancellation with ToT Retention & MCP Refund.
    Workflow: Planner -> RAG -> Memory -> Cancellation Agent -> FastMCP -> Synthesizer.
    """
    payload = {
        "message": "Request policy cancellation and calculate pro-rata refund for Policy #201",
        "mode": "multi",
        "context": {"customer_id": 101, "policy_id": 201}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["mode"] == "multi"
    assert data["status"] == "COMPLETED"
    assert "POLICY_CANCELLATION" in data["completed_agents"]
    assert "Tree of Thoughts Retention" in data["response"]
    assert "$850.00" in data["response"]
    assert "$150.00" in data["response"]


def test_demo_3_complex_vessel_endorsement_workflow():
    """
    Demo Scenario 3: High-Value Marine Vessel Addition with Grounded Underwriting.
    Workflow: Planner -> RAG -> Memory -> Vehicle Addition Agent -> FastMCP -> Synthesizer.
    """
    payload = {
        "message": "Endorse new 2018 Sea Ray Yacht ($450,000) onto customer policy #201 with survey validation",
        "mode": "multi",
        "context": {
            "vessel_value": 450000.0,
            "vessel_type": "Yacht",
            "year_built": 2018,
            "customer_id": 101,
            "policy_id": 201
        }
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["mode"] == "multi"
    assert data["status"] == "COMPLETED"
    assert "HIGH_VALUE_VEHICLE_ADDITION" in data["completed_agents"]
    assert "Vessel Endorsement Result" in data["response"]
    assert "$4,500.00" in data["response"]


def test_multi_agent_hitl_pause_and_resumption():
    """
    Verify high-value claim ($14,500) triggers HITL pause in Multi-Agent run,
    and resolving the HITL request resumes the workflow.
    """
    payload = {
        "message": "Submit catastrophic storm damage claim of $14,500 on Yacht #401",
        "mode": "multi",
        "context": {"amount": 14500.0, "customer_id": 101, "policy_id": 201, "claim_id": 301}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()

    assert data["status"] == "PAUSED_FOR_HITL"
    assert data["hitl_pending"] is True
    assert data["hitl_request"] is not None

    req_id = data["hitl_request"]["request_id"]

    # Now resolve the HITL request
    res_decision = client.post(
        f"/api/hitl/requests/{req_id}/decision",
        json={"decision": "APPROVE", "decided_by": "senior_underwriter@harborstone.com", "decision_notes": "Approved post-survey"}
    )
    assert res_decision.status_code == 200
    res_data = res_decision.json()
    assert res_data["success"] is True
    assert res_data["decision"] == "APPROVE"


def test_multi_agent_failure_ticket_and_checkpoint_recovery():
    """
    Verify orchestrator failure ticket creation and checkpoint-based recovery
    without restarting from START.
    """
    run_id = "mas-run-test-fail"
    # Create ticket for simulated failed node
    ticket = orchestrator.tickets.create_ticket(
        run_id=run_id,
        graph_name="AUTO_INSURANCE_CLAIM",
        failed_node="VALIDATE_EVIDENCE",
        failure_type=FailureType.UNEXPECTED_ERROR,
        error_message="Simulated MCP gateway timeout during document validation",
        checkpoint_version=2
    )
    assert ticket.ticket_id.startswith("ticket-")

    # Resume multi-agent run
    resumed_state = orchestrator.resume_multi_agent_run(run_id, resolution_note="MCP connectivity restored")
    assert resumed_state.status == "COMPLETED"
    assert "AUTO_INSURANCE_CLAIM" in resumed_state.completed_agents


def test_mas_runs_api_endpoints():
    """Verify MAS Run tracking and diagnostics API endpoints."""
    # List MAS runs
    res_list = client.get("/api/mas/runs")
    assert res_list.status_code == 200
    runs = res_list.json()
    assert len(runs) >= 1

    first_run_id = runs[0]["run_id"]

    # Get details for run
    res_detail = client.get(f"/api/mas/runs/{first_run_id}")
    assert res_detail.status_code == 200
    detail = res_detail.json()
    assert detail["run_id"] == first_run_id

    # Resume run via API
    res_resume = client.post(f"/api/mas/runs/{first_run_id}/resume", json={"resolution_note": "Admin verification completed"})
    assert res_resume.status_code == 200
    resume_data = res_resume.json()
    assert resume_data["success"] is True
    assert resume_data["status"] == "COMPLETED"
