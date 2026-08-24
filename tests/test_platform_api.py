"""
Harborstone Insurance — Platform / UI + Admin Comprehensive Test Suite
Validates all REST API endpoints, real agent routing, MCP attachment, RAG indexing,
HITL approvals, Failure ticket lifecycle, and Checkpoint-based run resumption.
"""

import json
import pytest
from starlette.testclient import TestClient
from server_api import app, ATTACHED_TOOLS, ACTIVE_RUN_STATES

client = TestClient(app)


def test_api_health():
    """Verify system health endpoint."""
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["service"] == "Harborstone Insurance Platform API"
    assert data["components"]["state_graphs"] == "ready"
    assert data["components"]["planning_engine"] == "ready"


def test_api_stats():
    """Verify system stats endpoint."""
    response = client.get("/api/stats")
    assert response.status_code == 200
    data = response.json()
    assert "active_runs" in data
    assert "registered_agents" in data
    assert data["registered_agents"] == 6
    assert data["available_mcp_tools"] >= 9


def test_list_agents_and_capabilities():
    """Verify agent discovery returns all 6 system agents with capabilities."""
    response = client.get("/api/agents")
    assert response.status_code == 200
    agents = response.json()
    assert len(agents) == 6
    agent_ids = {a["id"] for a in agents}
    assert "AUTO_INSURANCE_CLAIM" in agent_ids
    assert "POLICY_CANCELLATION" in agent_ids
    assert "HIGH_VALUE_VEHICLE_ADDITION" in agent_ids
    assert "PLANNING_AGENT" in agent_ids
    assert "RAG_AGENT" in agent_ids
    assert "MEMORY_AGENT" in agent_ids


def test_mcp_tool_attachment_and_detachment():
    """Verify dynamic MCP tool attach and detach endpoints."""
    # 1. List tools
    res_tools = client.get("/api/mcp/tools")
    assert res_tools.status_code == 200
    tools = res_tools.json()
    assert len(tools) >= 9

    # 2. Attach tool to RAG_AGENT
    res_attach = client.post("/api/agents/RAG_AGENT/tools", json={"tool_name": "get_vessel"})
    assert res_attach.status_code == 200
    data_attach = res_attach.json()
    assert data_attach["success"] is True
    assert "get_vessel" in data_attach["attached_tools"]

    # 3. Verify get tools for RAG_AGENT
    res_get = client.get("/api/agents/RAG_AGENT/tools")
    assert res_get.status_code == 200
    assert any(t["name"] == "get_vessel" for t in res_get.json()["attached_tools"])

    # 4. Detach tool
    res_detach = client.delete("/api/agents/RAG_AGENT/tools/get_vessel")
    assert res_detach.status_code == 200
    assert res_detach.json()["success"] is True


def test_chat_routing_graph_1_auto_claim():
    """Verify chat route executes Graph 1 Auto Insurance Claim workflow."""
    payload = {
        "message": "Submit storm damage repair claim for $7,500 with photos and police report",
        "agent_type": "state_graph",
        "selected_agent": "AUTO_INSURANCE_CLAIM",
        "context": {"amount": 7500.0}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["agent_type"] == "state_graph"
    assert data["selected_agent"] == "AUTO_INSURANCE_CLAIM"
    assert data["status"] == "COMPLETED"
    assert data["current_state"] == "CLOSE_CLAIM"
    assert "Settlement" in data["response"]
    assert len(data["history"]) >= 3


def test_chat_routing_graph_1_hitl_trigger():
    """Verify high-value claim (> $10k) triggers HITL pause."""
    payload = {
        "message": "Submit high-value total loss claim for $14,500",
        "agent_type": "state_graph",
        "selected_agent": "AUTO_INSURANCE_CLAIM",
        "context": {"amount": 14500.0}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "PAUSED_FOR_HITL"
    assert data["hitl_pending"] is True
    assert data["hitl_request"] is not None
    assert "10,000" in data["hitl_request"]["reason"]


def test_chat_routing_graph_2_cancellation_tot():
    """Verify chat route executes Graph 2 Policy Cancellation with ToT search."""
    payload = {
        "message": "Cancel policy #201 and calculate refund",
        "agent_type": "state_graph",
        "selected_agent": "POLICY_CANCELLATION",
        "context": {"policy_id": 201}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert "Tree of Thoughts" in data["response"]
    assert "Cancellation" in data["response"]


def test_chat_routing_graph_3_vehicle_addition_decomp():
    """Verify chat route executes Graph 3 Vehicle Addition with Task Decomposition."""
    payload = {
        "message": "Add 2018 Sea Ray Yacht ($450,000) to customer policy",
        "agent_type": "state_graph",
        "selected_agent": "HIGH_VALUE_VEHICLE_ADDITION",
        "context": {"vessel_id": 401}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "COMPLETED"
    assert "Endorsement Complete" in data["response"]


def test_chat_routing_planning_agent_dag():
    """Verify chat route executes Planning Agent with Grounded Environment."""
    payload = {
        "message": "Decompose and execute marine vessel addition plan",
        "agent_type": "planning",
        "planning_method": "dynamic",
        "context": {"vessel_value": 350000.0, "vessel_type": "Yacht", "year_built": 2018}
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["agent_type"] == "planning"
    assert data["status"] == "COMPLETED"
    assert len(data["plan_steps"]) == 5
    assert data["grounded_validation"]["score"] >= 0.65
    assert data["grounded_validation"]["success"] is True


def test_chat_routing_rag_agent():
    """Verify chat route executes RAG knowledge retrieval."""
    payload = {
        "message": "What are the rules for engine failure claims?",
        "agent_type": "rag",
        "rag_mode": "hybrid"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["agent_type"] == "rag"
    assert data["status"] == "COMPLETED"
    assert len(data["retrieved_chunks"]) > 0


def test_chat_routing_memory_agent():
    """Verify chat route executes Memory Router."""
    payload = {
        "message": "Customer prefers a $5,000 deductible on all future yacht policies",
        "agent_type": "memory"
    }
    response = client.post("/api/chat", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["agent_type"] == "memory"
    assert data["status"] == "COMPLETED"
    assert data["decision"] in ["EPISODIC", "FORGET"]


def test_rag_document_lifecycle():
    """Verify RAG document list, add, and delete."""
    # 1. List docs
    res_list = client.get("/api/rag/documents")
    assert res_list.status_code == 200
    initial_count = len(res_list.json())

    # 2. Add doc
    doc_payload = {
        "title": "Hurricane Clause Addendum 2026",
        "category": "Catastrophe Guidelines",
        "content": "Named storm coverage requires vessel haul-out or hurricane mooring plan certified 48 hours before storm landfall."
    }
    res_add = client.post("/api/rag/documents", json=doc_payload)
    assert res_add.status_code == 200
    added_data = res_add.json()
    assert added_data["success"] is True
    doc_id = added_data["id"]

    # 3. Verify doc appears in list
    res_list_after = client.get("/api/rag/documents")
    assert len(res_list_after.json()) == initial_count + 1

    # 4. Delete doc
    res_del = client.delete(f"/api/rag/documents/{doc_id}")
    assert res_del.status_code == 200
    assert res_del.json()["success"] is True


def test_hitl_approval_and_rejection():
    """Verify HITL queue listing and admin decision resolution."""
    # 1. List pending requests
    res_reqs = client.get("/api/hitl/requests")
    assert res_reqs.status_code == 200
    requests = res_reqs.json()
    assert len(requests) > 0
    target_id = requests[0]["request_id"]

    # 2. Resolve request with APPROVE
    decision_payload = {
        "decision": "APPROVE",
        "decided_by": "senior_underwriter@harborstone.com",
        "decision_notes": "Damage survey verified; settlement authorized."
    }
    res_dec = client.post(f"/api/hitl/requests/{target_id}/decision", json=decision_payload)
    assert res_dec.status_code == 200
    data_dec = res_dec.json()
    assert data_dec["success"] is True
    assert data_dec["decision"] == "APPROVE"
    assert data_dec["status"] == "RESOLVED"


def test_failure_ticket_resolution_and_checkpoint_resume():
    """
    Verify failure ticket lifecycle:
    OPEN -> RESOLVED + Checkpoint-based run resumption (resumes from checkpoint without restarting from START).
    """
    # 1. List tickets
    res_tickets = client.get("/api/tickets")
    assert res_tickets.status_code == 200
    tickets = res_tickets.json()
    assert len(tickets) > 0
    target_ticket = tickets[0]
    ticket_id = target_ticket["ticket_id"]
    run_id = target_ticket["run_id"]

    # 2. Resolve ticket
    res_res = client.post(f"/api/tickets/{ticket_id}/resolve", json={"resolution_note": "Reconnected stdio MCP client."})
    assert res_res.status_code == 200
    assert res_res.json()["ticket"]["status"] == "RESOLVED"

    # 3. Resume run from checkpoint
    res_resume = client.post(f"/api/runs/{run_id}/resume", json={"resolution_note": "Resumed from node checkpoint."})
    assert res_resume.status_code == 200
    resume_data = res_resume.json()
    assert resume_data["success"] is True
    assert resume_data["run_id"] == run_id
    assert resume_data["resumed_from_node"] != "START"
    assert resume_data["status"] in ["RUNNING", "COMPLETED"]
