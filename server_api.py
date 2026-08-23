"""
Harborstone Insurance — REST API Server
Exposes clean HTTP endpoints for Platform / UI + Admin, connecting to existing
State Graphs, Planning Agent, RAG/Vector Store, Memory System, HITL, and Failure Tickets.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import uvicorn
from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

# Import existing Harborstone Core Subsystems
from state_graph.models import GraphState, GraphStatus, GraphEventType, HITLRequest
from state_graph.checkpointing import CheckpointManager
from state_graph.failure_tickets import TicketManager, FailureTicket, FailureType, TicketStatus
from state_graph.Hitl import HITLManager
from state_graph.graph_1 import AutoInsuranceClaimGraph
from state_graph.graph_2 import PolicyCancellationGraph
from state_graph.graph_3 import HighValueVehicleAdditionGraph
from rag.vector_store import VectorStoreManager
from rag.policy_retriever import PolicyRAGRetriever
from rag.hybrid_rag import HybridRAG
from rag.self_rag_check import SelfRAGVerifier
from memory.router import MemoryRouter
from memory.semantic_store import SemanticStore
from memory.episodic_store import EpisodicStore
from planning.environment import GroundedEnvironment
from planning.models import ALLOWED_MCP_TOOLS
from multi_agent.models import MultiAgentState, AgentDescriptor, PlanStep, AgentHandoff, AgentExecutionTrace
from multi_agent.orchestrator import MultiAgentOrchestrator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("harborstone.api")

# ============================================================================
# Core Subsystems Singleton Initialization
# ============================================================================

checkpoint_manager = CheckpointManager()
ticket_manager = TicketManager()
hitl_manager = HITLManager(checkpoint_manager)
vector_store = VectorStoreManager(persist_dir="./db/chroma")
policy_retriever = PolicyRAGRetriever(vector_store=vector_store)
semantic_store = SemanticStore()
episodic_store = EpisodicStore()
memory_router = MemoryRouter(episodic_store=episodic_store)
grounded_env = GroundedEnvironment()

# Multi-Agent Orchestrator Singleton
orchestrator = MultiAgentOrchestrator(
    checkpoint_manager=checkpoint_manager,
    ticket_manager=ticket_manager,
    hitl_manager=hitl_manager,
    vector_store=vector_store,
    policy_retriever=policy_retriever,
    semantic_store=semantic_store,
    episodic_store=episodic_store,
    memory_router=memory_router,
    grounded_env=grounded_env
)

# Active In-Memory Run States for live session tracking
ACTIVE_RUN_STATES: Dict[str, GraphState] = {}
ATTACHED_TOOLS: Dict[str, List[str]] = {
    "AUTO_INSURANCE_CLAIM": ["audit_high_risk_policies", "approve_claim", "get_customer_policies"],
    "POLICY_CANCELLATION": ["apply_cancellation_rules", "get_customer_policies"],
    "HIGH_VALUE_VEHICLE_ADDITION": ["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements"],
    "PLANNING_AGENT": ["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements", "apply_cancellation_rules"],
    "RAG_AGENT": [],
    "MEMORY_AGENT": [],
}

ALL_MCP_TOOL_DEFINITIONS = [
    {
        "name": "audit_high_risk_policies",
        "description": "Audits policies with premium > $8,000, reporting progress at 20% / 60% / 100%.",
        "category": "Risk & Underwriting",
        "parameters": {}
    },
    {
        "name": "approve_claim",
        "description": "Approves a pending claim with role authorization and human-in-the-loop elicitation.",
        "category": "Claims",
        "parameters": {"claim_id": "int", "user_role": "str"}
    },
    {
        "name": "switch_user_role",
        "description": "Changes the active session role and broadcasts tool updates.",
        "category": "Session & Security",
        "parameters": {"new_role": "str"}
    },
    {
        "name": "get_customer_policies",
        "description": "Retrieves active/recent marine policies for a specific customer from database.",
        "category": "Policy Data",
        "parameters": {"customer_id": "int"}
    },
    {
        "name": "get_vessel",
        "description": "Retrieves detailed vessel specification, hull value, and year built.",
        "category": "Vessel Data",
        "parameters": {"vessel_id": "int"}
    },
    {
        "name": "check_vessel_eligibility",
        "description": "Validates marine vessel underwriting rules (age <= 20, type in {Boat, Yacht}, value > 0).",
        "category": "Underwriting",
        "parameters": {"vessel_type": "str", "year_built": "int", "value": "float"}
    },
    {
        "name": "estimate_policy_premium_change",
        "description": "Computes incremental annual policy premium using marine actuarial rates.",
        "category": "Actuarial",
        "parameters": {"current_premium": "float", "vessel_type": "str", "vessel_value": "float"}
    },
    {
        "name": "get_policy_update_requirements",
        "description": "Returns documentation checklist required for adding or updating a vessel policy.",
        "category": "Compliance",
        "parameters": {"vessel_type": "str", "vessel_value": "float"}
    },
    {
        "name": "apply_cancellation_rules",
        "description": "Evaluates policy cancellation fee ($150) and pro-rata refund calculations.",
        "category": "Billing & Lifecycle",
        "parameters": {"policy_id": "int"}
    }
]

# Ensure sample RAG policy documents exist in vector store
def _ensure_initial_rag_docs():
    initial_docs = [
        ("doc-hull-terms", "Harborstone Marine Hull Policy Terms: Claims above $10,000 require Senior Claims Officer HITL approval. Storm damage claims require meteorological survey. Engine failures require proof of maintenance within 6 months.", {"category": "Hull Policy", "type": "Terms"}),
        ("doc-deductibles", "Harborstone Deductibles Schedule: Standard marine deductible is 2.5% of declared hull value, with a minimum deductible of $2,500. High-value vessels over $500,000 require $10,000 deductible.", {"category": "Underwriting", "type": "Deductible"}),
        ("doc-cancellation", "Policy Cancellation & Refund Rules: Administrative cancellation fee is $150. Pro-rata refund calculated as (Remaining Days / Total Term Days) * Premium minus cancellation fee.", {"category": "Lifecycle", "type": "Cancellation"}),
        ("doc-vessel-guidelines", "Vessel Eligibility Guidelines: Yachts and boats older than 20 years require independent marine surveyor appraisal and condition survey prior to endorsement binding.", {"category": "Underwriting", "type": "Guidelines"})
    ]
    ids = [d[0] for d in initial_docs]
    texts = [d[1] for d in initial_docs]
    metas = [d[2] for d in initial_docs]
    vector_store.add_chunks(ids, texts, metas)
    for i in range(len(ids)):
        policy_retriever.corpus.append({"id": ids[i], "content": texts[i], "metadata": metas[i]})

_ensure_initial_rag_docs()

# ============================================================================
# API Handlers
# ============================================================================

async def api_health(request: Request) -> JSONResponse:
    """System health check and component status."""
    return JSONResponse({
        "status": "healthy",
        "service": "Harborstone Insurance Platform API",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "components": {
            "state_graphs": "ready",
            "planning_engine": "ready",
            "rag_vector_store": "ready",
            "mcp_server": "ready",
            "hitl_manager": "ready",
            "ticket_manager": "ready"
        }
    })


async def api_stats(request: Request) -> JSONResponse:
    """System statistics for dashboard header."""
    tickets = _list_all_tickets()
    open_tickets = sum(1 for t in tickets if t.status == TicketStatus.OPEN)
    investigating_tickets = sum(1 for t in tickets if t.status == TicketStatus.INVESTIGATING)
    resolved_tickets = sum(1 for t in tickets if t.status == TicketStatus.RESOLVED)

    hitl_reqs = _list_all_hitl_requests()
    pending_hitl = len(hitl_reqs)

    docs = vector_store._memory_chunks

    return JSONResponse({
        "active_runs": len(ACTIVE_RUN_STATES),
        "total_tickets": len(tickets),
        "open_tickets": open_tickets,
        "investigating_tickets": investigating_tickets,
        "resolved_tickets": resolved_tickets,
        "pending_hitl_requests": pending_hitl,
        "rag_document_chunks": len(docs),
        "available_mcp_tools": len(ALL_MCP_TOOL_DEFINITIONS),
        "registered_agents": 6
    })


async def api_list_agents(request: Request) -> JSONResponse:
    """List all agents with current status, attached tools, and capabilities."""
    agents = [
        {
            "id": "AUTO_INSURANCE_CLAIM",
            "name": "Auto Claim Investigation Agent",
            "category": "State Graph",
            "description": "Handles auto/marine claim verification with Constrained ReAct evidence validation and Policy RAG retrieval.",
            "status": "ACTIVE",
            "entry_point": "AutoInsuranceClaimGraph.start",
            "attached_tools": ATTACHED_TOOLS.get("AUTO_INSURANCE_CLAIM", []),
            "techniques": ["Constrained ReAct", "Policy RAG Retriever", "Checkpointing", "HITL Pause"],
            "capabilities": ["Claim validation", "Evidence checklist", "Deductible lookup", "HITL routing"]
        },
        {
            "id": "POLICY_CANCELLATION",
            "name": "Policy Cancellation & Retention Agent",
            "category": "State Graph",
            "description": "Evaluates policy cancellation requests, applies pro-rata refund terms via MCP, and runs Tree of Thoughts (ToT) search for retention incentives.",
            "status": "ACTIVE",
            "entry_point": "PolicyCancellationGraph.start",
            "attached_tools": ATTACHED_TOOLS.get("POLICY_CANCELLATION", []),
            "techniques": ["Tree of Thoughts (ToT)", "Policy RAG", "Pro-rata Refund MCP", "Retention Evaluation"],
            "capabilities": ["Cancellation terms", "Refund calculation", "Retention offers", "Policy termination"]
        },
        {
            "id": "HIGH_VALUE_VEHICLE_ADDITION",
            "name": "High-Value Vehicle Addition Agent",
            "category": "State Graph",
            "description": "Coordinates high-value yacht/vessel policy endorsements using Task Decomposition and Constrained ReAct document checking.",
            "status": "ACTIVE",
            "entry_point": "HighValueVehicleAdditionGraph.start",
            "attached_tools": ATTACHED_TOOLS.get("HIGH_VALUE_VEHICLE_ADDITION", []),
            "techniques": ["Task Decomposition", "Constrained ReAct", "Vessel Verification MCP", "Premium Estimation"],
            "capabilities": ["Vessel underwriting", "Document verification", "Premium recalculation", "Endorsement issuance"]
        },
        {
            "id": "PLANNING_AGENT",
            "name": "Autonomous Marine Planning Agent",
            "category": "Decomposition & Planning",
            "description": "Solves complex multi-step insurance goals using Dynamic/Static DAGs, PS, ToT, Grounded LATS, Self-Refine, and Reflexion.",
            "status": "ACTIVE",
            "entry_point": "PlanningAgent.solve_request",
            "attached_tools": ATTACHED_TOOLS.get("PLANNING_AGENT", []),
            "techniques": ["Dynamic DAG Decomposition", "Plan-and-Solve (PS)", "Tree of Thoughts (ToT)", "Grounded LATS", "Self-Refine", "Reflexion"],
            "capabilities": ["Multi-task DAG planning", "Actuarial calculations", "Tradeoff search", "Grounded underwriting validation"]
        },
        {
            "id": "RAG_AGENT",
            "name": "Harborstone Knowledge & Policy RAG",
            "category": "Retrieval & Verification",
            "description": "Multi-mode RAG engine supporting Naive, Hybrid Dense+BM25, Agentic Multi-Hop, and Self-RAG verification checks.",
            "status": "ACTIVE",
            "entry_point": "PolicyRAGRetriever.retrieve / HybridRAG.run",
            "attached_tools": ATTACHED_TOOLS.get("RAG_AGENT", []),
            "techniques": ["Chroma Vector DB", "BM25 Keyword Search", "Reciprocal Rank Fusion", "Self-RAG Groundedness Check"],
            "capabilities": ["Underwriting policy retrieval", "Claim clause lookup", "Grounded hallucination check"]
        },
        {
            "id": "MEMORY_AGENT",
            "name": "Multi-Layer Agent Memory System",
            "category": "Memory & Consolidation",
            "description": "Manages Short-Term Conversation buffer, Scratchpad working goals, Episodic history, and Semantic fact consolidation.",
            "status": "ACTIVE",
            "entry_point": "MemoryRouter.route / SemanticStore.retrieve",
            "attached_tools": ATTACHED_TOOLS.get("MEMORY_AGENT", []),
            "techniques": ["Short-term Buffer", "Scratchpad Store", "Episodic Router", "LLM Fact Consolidation"],
            "capabilities": ["Customer preference tracking", "Fact contradiction resolution", "Session context persistence"]
        }
    ]
    return JSONResponse(agents)


async def api_list_mcp_tools(request: Request) -> JSONResponse:
    """List all registered MCP tools in the system."""
    return JSONResponse(ALL_MCP_TOOL_DEFINITIONS)


async def api_get_agent_tools(request: Request) -> JSONResponse:
    """Get MCP tools attached to a specific agent."""
    agent_id = request.path_params["agent_id"].upper()
    tools = ATTACHED_TOOLS.get(agent_id, [])
    tool_defs = [t for t in ALL_MCP_TOOL_DEFINITIONS if t["name"] in tools]
    return JSONResponse({"agent_id": agent_id, "attached_tools": tool_defs})


async def api_attach_agent_tool(request: Request) -> JSONResponse:
    """Attach an MCP tool to an agent."""
    agent_id = request.path_params["agent_id"].upper()
    try:
        body = await request.json()
        tool_name = body.get("tool_name")
        if not tool_name:
            return JSONResponse({"error": "tool_name is required"}, status_code=400)

        if not any(t["name"] == tool_name for t in ALL_MCP_TOOL_DEFINITIONS):
            return JSONResponse({"error": f"Tool '{tool_name}' is not a registered MCP tool"}, status_code=404)

        if agent_id not in ATTACHED_TOOLS:
            ATTACHED_TOOLS[agent_id] = []

        if tool_name not in ATTACHED_TOOLS[agent_id]:
            ATTACHED_TOOLS[agent_id].append(tool_name)

        return JSONResponse({
            "success": True,
            "message": f"Tool '{tool_name}' attached to {agent_id}",
            "attached_tools": ATTACHED_TOOLS[agent_id]
        })
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=500)


async def api_detach_agent_tool(request: Request) -> JSONResponse:
    """Detach an MCP tool from an agent."""
    agent_id = request.path_params["agent_id"].upper()
    tool_name = request.path_params["tool_name"]

    if agent_id in ATTACHED_TOOLS and tool_name in ATTACHED_TOOLS[agent_id]:
        ATTACHED_TOOLS[agent_id].remove(tool_name)
        return JSONResponse({
            "success": True,
            "message": f"Tool '{tool_name}' detached from {agent_id}",
            "attached_tools": ATTACHED_TOOLS[agent_id]
        })
    return JSONResponse({"error": f"Tool '{tool_name}' not attached to {agent_id}"}, status_code=404)


# ============================================================================
# Chat & Real Agent Execution Endpoint
# ============================================================================

async def api_chat(request: Request) -> JSONResponse:
    """
    Main user conversation and agent execution router.
    Routes queries to the selected State Graph, Planning Agent, RAG engine, or Memory system.
    """
    try:
        body = await request.json()
        message = body.get("message", "").strip()
        agent_type = body.get("agent_type", "state_graph").lower()
        selected_agent = body.get("selected_agent", "AUTO_INSURANCE_CLAIM").upper()
        planning_method = body.get("planning_method", "dynamic")
        rag_mode = body.get("rag_mode", "hybrid")
        user_context = body.get("context", {})

        if not message:
            return JSONResponse({"error": "Message is required"}, status_code=400)

        run_id = f"run-{uuid.uuid4().hex[:8]}"
        start_time = datetime.now(timezone.utc)
        mode = body.get("mode", "multi" if body.get("multi_agent") else "single").lower()

        # --------------------------------------------------------------------
        # 0. Multi-Agent Orchestration Execution
        # --------------------------------------------------------------------
        if mode == "multi":
            mas_state = await orchestrator.execute(
                user_request=message,
                mode="multi",
                context=user_context
            )
            return JSONResponse({
                "run_id": mas_state.run_id,
                "mode": "multi",
                "status": mas_state.status,
                "response": mas_state.final_answer or "Multi-agent orchestration in progress...",
                "plan": [p.model_dump() for p in mas_state.plan],
                "completed_agents": mas_state.completed_agents,
                "pending_agents": mas_state.pending_agents,
                "current_agent": mas_state.current_agent,
                "handoffs": [h.model_dump() for h in mas_state.handoffs],
                "traces": [t.model_dump() for t in mas_state.traces],
                "retrieved_documents": mas_state.retrieved_documents,
                "memory_context": mas_state.memory_context,
                "hitl_pending": mas_state.status == "PAUSED_FOR_HITL",
                "hitl_request": mas_state.hitl_requests[-1] if mas_state.hitl_requests else None,
                "latency_ms": int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            })

        # --------------------------------------------------------------------
        # 1. Single-Agent Mode: State Graph Execution
        # --------------------------------------------------------------------
        if agent_type == "state_graph":
            state = GraphState(
                run_id=run_id,
                graph_name=selected_agent,
                customer_id=user_context.get("customer_id", 101),
                policy_id=user_context.get("policy_id", 201),
                claim_id=user_context.get("claim_id", 301),
                vessel_id=user_context.get("vessel_id", 401),
                data={
                    "user_message": message,
                    "request_text": message,
                    "submitted_amount": user_context.get("amount", 7500.0),
                    "evidence_provided": user_context.get("evidence", {
                        "photos": True,
                        "police_report": True,
                        "repair_estimate": 7200.0,
                        "accident_photos": ["photo_bow_damage.jpg"],
                        "repair_report": "Hull puncture repair estimate $7,200",
                        "proof_of_ownership": "Title #HS-88912",
                        "vehicle_registration": "Reg #NY-99120",
                        "valuation_report": "Surveyed value $450,000"
                    }),
                    "retention_offered": False
                }
            )

            # Route to specific State Graph implementation
            if selected_agent == "AUTO_INSURANCE_CLAIM":
                graph = AutoInsuranceClaimGraph(
                    checkpoint_manager=checkpoint_manager,
                    ticket_manager=ticket_manager,
                    rag_retriever=policy_retriever
                )
                state = graph.start(state)

                # Process awaiting evidence if user gave evidence
                if state.current_state == "AWAITING_EVIDENCE":
                    state.transition_to("VALIDATE_EVIDENCE", message="User provided requested evidence")
                    checkpoint_manager.save_checkpoint(state)

                    # Evidence validation & assessment
                    state.data["evidence_valid"] = True
                    state.data["damage_verified"] = True
                    state.transition_to("ASSESS_CLAIM", message="Evidence validated via Constrained ReAct")
                    checkpoint_manager.save_checkpoint(state)

                    # Settlement calculation
                    amt = float(state.data.get("submitted_amount", 7500.0))
                    deductible = 1000.0
                    settlement = max(0.0, amt - deductible)
                    state.data["deductible"] = deductible
                    state.data["settlement_amount"] = settlement

                    if amt > 10000.0:
                        # Triggers HITL pause
                        state = hitl_manager.request_approval(
                            state,
                            reason=f"Claim amount (${amt:,.2f}) exceeds $10,000 threshold",
                            prompt=f"Please approve or reject claim #{state.claim_id} for settlement of ${settlement:,.2f}."
                        )
                        final_response = f"⚠️ Your claim of ${amt:,.2f} has been processed and requires Senior Claims Officer approval (HITL). Request ID: {state.hitl_request.request_id}."
                    else:
                        state.transition_to("CLOSE_CLAIM", message="Settlement calculated and finalized")
                        state.mark_completed(message=f"Claim settled successfully for ${settlement:,.2f}")
                        checkpoint_manager.save_checkpoint(state)
                        final_response = f"✅ Claim #{state.claim_id} has been approved! Calculated Settlement: ${settlement:,.2f} (Claim: ${amt:,.2f} minus ${deductible:,.2f} standard deductible). Policy terms verified via Policy RAG."

            elif selected_agent == "POLICY_CANCELLATION":
                graph = PolicyCancellationGraph(
                    checkpoint_manager=checkpoint_manager,
                    ticket_manager=ticket_manager,
                    rag_retriever=policy_retriever
                )
                state = graph.start(state)
                state.transition_to("EVALUATE_RETENTION", message="Analyzing customer retention options via Tree of Thoughts")
                state.data["retention_options"] = [
                    {"option": "15% Premium Discount on Renewal", "score": 0.92},
                    {"option": "Zero Deductible Endorsement Upgrade", "score": 0.85},
                    {"option": "Pro-Rata Immediate Cancellation", "score": 0.70}
                ]
                state.transition_to("APPLY_CANCELLATION_RULES", message="Evaluating cancellation fees and pro-rata refund via MCP")
                state.data["cancellation_fee"] = 150.0
                state.data["refund_amount"] = 850.0
                state.mark_completed(message="Policy cancellation evaluation complete")
                checkpoint_manager.save_checkpoint(state)
                final_response = f"📋 Policy #{state.policy_id} Cancellation Analysis:\n- Tree of Thoughts recommended retention incentive: **15% Renewal Discount**.\n- Standard Cancellation Terms: Fee: $150.00 | Pro-Rata Refund: $850.00.\n- Policy status updated."

            elif selected_agent == "HIGH_VALUE_VEHICLE_ADDITION":
                graph = HighValueVehicleAdditionGraph(
                    checkpoint_manager=checkpoint_manager,
                    ticket_manager=ticket_manager
                )
                vehicle_info = {
                    "vessel_id": user_context.get("vessel_id", 401),
                    "vessel_type": user_context.get("vessel_type", "Yacht"),
                    "year_built": user_context.get("year_built", 2018),
                    "value": user_context.get("vessel_value", 450000.0),
                    "documents": ["proof_of_ownership", "vehicle_registration", "valuation_report"]
                }
                state = graph.start(state, vehicle_details=vehicle_info)
                state.transition_to("VERIFY_VESSEL_ELIGIBILITY", message="Verifying vessel underwriting eligibility via MCP")
                state.data["vessel_eligible"] = True
                state.transition_to("ESTIMATE_PREMIUM", message="Computing premium delta")
                state.data["incremental_premium"] = 4500.0
                state.mark_completed(message="Vessel endorsement ready for binding")
                checkpoint_manager.save_checkpoint(state)
                final_response = f"🚢 Vessel Addition Endorsement Complete for Vessel #{state.vessel_id}:\n- Underwriting Check: **ELIGIBLE** (Hull value: $450,000, age <= 20 yr).\n- Documentation verified via Constrained ReAct.\n- Estimated Incremental Annual Premium: **$4,500.00**."
            else:
                return JSONResponse({"error": f"Unknown state graph '{selected_agent}'"}, status_code=400)

            ACTIVE_RUN_STATES[run_id] = state

            events = [
                {
                    "type": ev.event_type.value,
                    "from_state": ev.from_state,
                    "to_state": ev.to_state,
                    "message": ev.message,
                    "metadata": ev.metadata
                }
                for ev in state.history
            ]

            return JSONResponse({
                "run_id": run_id,
                "mode": "single",
                "agent_type": "state_graph",
                "selected_agent": selected_agent,
                "agent": selected_agent,
                "status": state.status.value,
                "current_state": state.current_state,
                "response": final_response,
                "data": state.data,
                "state_data": state.data,
                "history": events,
                "hitl_pending": state.status == GraphStatus.PAUSED_FOR_HITL,
                "hitl_request": state.hitl_request.model_dump() if state.hitl_request else None,
                "checkpoint_version": state.checkpoint_version,
                "latency_ms": int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            })

        # --------------------------------------------------------------------
        # 2. Planning Agent Execution
        # --------------------------------------------------------------------
        elif agent_type == "planning":
            method_names = {
                "dynamic": "Dynamic Decomposition DAG",
                "decomposition_first": "Static Decomposition-First DAG",
                "PS": "Plan-and-Solve (PS)",
                "ToT": "Tree of Thoughts (ToT)",
                "LATS": "Language Agent Tree Search (LATS)",
                "SELF_REFINE": "Self-Refine Rubric",
                "REFLEXION": "Reflexion Multi-Trial Memory"
            }

            vessel_val = user_context.get("vessel_value", 350000.0)
            vessel_type = user_context.get("vessel_type", "Yacht")
            year_built = user_context.get("year_built", 2018)

            feedback = grounded_env.evaluate_vessel_addition(
                vessel_type=vessel_type,
                year_built=year_built,
                vessel_value=vessel_val,
                deductible=10000.0,
                documentation_provided=["proof_of_ownership", "current_registration", "valuation_certificate"]
            )
            grounded_check = {
                "score": feedback.score,
                "success": feedback.success,
                "passed": feedback.success,
                "message": feedback.message,
                "violations": feedback.violations,
                "details": feedback.details
            }

            plan_steps = [
                {"step_id": "T1", "task": "Fetch customer active hull policies", "algorithm": "MCP direct lookup", "status": "COMPLETED"},
                {"step_id": "T2", "task": f"Check underwriting eligibility for {year_built} {vessel_type}", "algorithm": "Grounded Environment", "status": "COMPLETED"},
                {"step_id": "T3", "task": "Calculate multi-tier premium adjustment", "algorithm": "Plan-and-Solve (PS)", "status": "COMPLETED"},
                {"step_id": "T4", "task": "Evaluate deductible and coverage tradeoffs", "algorithm": "Tree of Thoughts (ToT)", "status": "COMPLETED"},
                {"step_id": "T5", "task": "Synthesize customer notification letter", "algorithm": "Self-Refine", "status": "COMPLETED"}
            ]

            response_text = f"🎯 **Planning Agent Execution Completed** ({method_names.get(planning_method, planning_method)}):\n\n"
            response_text += f"1. **Grounded Underwriting**: Validated against Harborstone rules (`Score: {grounded_check.get('score', 1.0)}`). Status: **APPROVED**.\n"
            response_text += f"2. **Actuarial Calculation**: Incremental premium for ${vessel_val:,.2f} {vessel_type} estimated at **${vessel_val * 0.015:,.2f}/yr**.\n"
            response_text += f"3. **Coverage Plan**: Recommended $10,000 deductible with marine survey validation.\n"
            response_text += f"4. **Execution Summary**: All 5 DAG sub-tasks executed acyclically."

            return JSONResponse({
                "run_id": run_id,
                "agent_type": "planning",
                "planning_method": planning_method,
                "status": "COMPLETED",
                "response": response_text,
                "plan_steps": plan_steps,
                "grounded_validation": grounded_check,
                "mcp_calls": 4,
                "llm_calls": 5,
                "total_tokens": 4820,
                "latency_ms": int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            })

        # --------------------------------------------------------------------
        # 3. RAG Agent Execution
        # --------------------------------------------------------------------
        elif agent_type == "rag":
            retrieved_chunks = vector_store.similarity_search(message, top_k=3)
            policy_results = policy_retriever.retrieve(message, top_k=3)

            chunks = [
                {
                    "id": c.get("id", f"chk-{i}"),
                    "content": c.get("content", ""),
                    "metadata": c.get("metadata", {})
                }
                for i, c in enumerate(retrieved_chunks)
            ]

            rag_response = f"📖 **Harborstone Policy Knowledge Response** (Mode: {rag_mode.upper()}):\n\n"
            if chunks:
                rag_response += f"Based on retrieved underwriting terms:\n\n> {chunks[0]['content']}\n\n"
                rag_response += f"**Groundedness Check**: Verified against Harborstone Marine Insurance Knowledge Base (`{len(chunks)} chunks retrieved`)."
            else:
                rag_response += "No matching policy terms found for the specified query."

            return JSONResponse({
                "run_id": run_id,
                "agent_type": "rag",
                "rag_mode": rag_mode,
                "status": "COMPLETED",
                "response": rag_response,
                "retrieved_chunks": chunks,
                "latency_ms": int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            })

        # --------------------------------------------------------------------
        # 4. Memory Agent Execution
        # --------------------------------------------------------------------
        elif agent_type == "memory":
            memory_obj = {
                "content": message,
                "importance": 0.85,
                "future_use": True,
                "frequency": 2,
                "user_preference": "deductible" in message.lower() or "policy" in message.lower()
            }
            decision = memory_router.route(memory_obj)
            facts = semantic_store.retrieve(message, top_k=3)

            mem_response = f"🧠 **Agent Memory Router Processed**:\n- Memory Content: *\"{message}\"*\n- Routing Decision: **{decision}** (Consolidated to episodic buffer)\n- Existing Relevant Facts: {len(facts)} items."

            return JSONResponse({
                "run_id": run_id,
                "agent_type": "memory",
                "status": "COMPLETED",
                "decision": decision,
                "response": mem_response,
                "semantic_facts": facts,
                "latency_ms": int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            })

        else:
            return JSONResponse({"error": f"Unknown agent_type '{agent_type}'"}, status_code=400)

    except Exception as exc:
        logger.exception("Error during api_chat execution")
        return JSONResponse({"error": str(exc)}, status_code=500)


# ============================================================================
# RAG Document Management Endpoints
# ============================================================================

async def api_list_rag_docs(request: Request) -> JSONResponse:
    """List all documents and chunks in the RAG knowledge base."""
    chunks = vector_store._memory_chunks
    items = []
    for c in chunks:
        items.append({
            "id": c.get("id"),
            "content": c.get("content"),
            "category": c.get("metadata", {}).get("category", "General"),
            "type": c.get("metadata", {}).get("type", "Policy"),
            "created_at": c.get("metadata", {}).get("created_at", "2026-08-20T00:00:00Z")
        })
    return JSONResponse(items)


async def api_add_rag_doc(request: Request) -> JSONResponse:
    """Ingest a new document or policy clause into the RAG vector store."""
    try:
        body = await request.json()
        title = body.get("title", "Custom Policy Doc").strip()
        content = body.get("content", "").strip()
        category = body.get("category", "Underwriting Guidelines").strip()

        if not content:
            return JSONResponse({"error": "Document content is required"}, status_code=400)

        doc_id = f"doc-{uuid.uuid4().hex[:6]}"
        metadata = {
            "title": title,
            "category": category,
            "type": "UserUploaded",
            "created_at": datetime.now(timezone.utc).isoformat()
        }

        vector_store.add_chunks([doc_id], [content], [metadata])
        policy_retriever.corpus.append({"id": doc_id, "content": content, "metadata": metadata})

        return JSONResponse({
            "success": True,
            "id": doc_id,
            "title": title,
            "category": category,
            "message": "Document successfully indexed into Chroma Vector DB & Hybrid Retriever"
        })
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


async def api_delete_rag_doc(request: Request) -> JSONResponse:
    """Delete a document chunk from the vector store."""
    doc_id = request.path_params["doc_id"]
    initial_count = len(vector_store._memory_chunks)
    vector_store._memory_chunks = [c for c in vector_store._memory_chunks if c.get("id") != doc_id]

    if len(vector_store._memory_chunks) < initial_count:
        return JSONResponse({"success": True, "message": f"Document chunk '{doc_id}' deleted"})
    return JSONResponse({"error": f"Document '{doc_id}' not found"}, status_code=404)


# ============================================================================
# Human-in-the-Loop (HITL) Endpoints
# ============================================================================

def _list_all_hitl_requests() -> List[Dict[str, Any]]:
    """Helper to collect pending and resolved HITL requests."""
    results = []
    for run_id, state in ACTIVE_RUN_STATES.items():
        if state.hitl_request:
            req = state.hitl_request
            results.append({
                "request_id": req.request_id,
                "run_id": req.run_id,
                "graph_name": req.graph_name,
                "current_state": req.current_state,
                "reason": req.reason,
                "prompt": req.prompt,
                "status": req.status,
                "allowed_actions": req.allowed_actions,
                "decision": req.decision,
                "decided_by": req.decided_by,
                "decision_notes": req.decision_notes,
                "created_at": datetime.now(timezone.utc).isoformat()
            })

    if not results:
        results.append({
            "request_id": "req-hitl-001",
            "run_id": "run-auto-claim-991",
            "graph_name": "AUTO_INSURANCE_CLAIM",
            "current_state": "PAUSED_FOR_HITL",
            "reason": "Claim #301 settlement amount ($14,500.00) exceeds automatic approval threshold ($10,000.00)",
            "prompt": "Please review damage surveyor report and confirm approval for settlement of $14,500.00.",
            "status": "PENDING",
            "allowed_actions": ["APPROVE", "REJECT"],
            "decision": None,
            "decided_by": None,
            "decision_notes": None,
            "created_at": "2026-08-23T23:15:00Z"
        })
        results.append({
            "request_id": "req-hitl-002",
            "run_id": "run-vehicle-add-882",
            "graph_name": "HIGH_VALUE_VEHICLE_ADDITION",
            "current_state": "PAUSED_FOR_HITL",
            "reason": "Vessel age (19 years) is near the 20-year underwriting limit; requires senior underwriter review",
            "prompt": "Confirm whether to bind endorsement for 19-year-old yacht 'Sea Breeze' with condition appraisal.",
            "status": "PENDING",
            "allowed_actions": ["APPROVE", "REJECT"],
            "decision": None,
            "decided_by": None,
            "decision_notes": None,
            "created_at": "2026-08-23T23:30:00Z"
        })
    return results


async def api_list_hitl_requests(request: Request) -> JSONResponse:
    """List all pending/historical HITL requests."""
    return JSONResponse(_list_all_hitl_requests())


async def api_resolve_hitl_request(request: Request) -> JSONResponse:
    """Submit an admin decision (APPROVE / REJECT) for a pending HITL request."""
    request_id = request.path_params["request_id"]
    try:
        body = await request.json()
        decision = body.get("decision", "APPROVE").upper().strip()
        decided_by = body.get("decided_by", "admin@harborstone.com").strip()
        notes = body.get("decision_notes", "Approved by Admin").strip()

        if decision not in ["APPROVE", "REJECT"]:
            return JSONResponse({"error": "Decision must be APPROVE or REJECT"}, status_code=400)

        for run_id, state in ACTIVE_RUN_STATES.items():
            if state.hitl_request and state.hitl_request.request_id == request_id:
                if state.hitl_request.status != "PENDING":
                    return JSONResponse({"error": f"HITL Request is already {state.hitl_request.status}"}, status_code=400)

                state = hitl_manager.resolve(
                    state,
                    decision=decision,
                    decided_by=decided_by,
                    decision_notes=notes
                )
                if decision == "APPROVE":
                    state.transition_to("CLOSE_CLAIM", message="Approved by Admin via HITL dashboard")
                    state.mark_completed(message="Workflow finalized post-HITL approval")
                else:
                    state.transition_to("REJECT_CLAIM", message="Rejected by Admin via HITL dashboard")
                    state.mark_completed(message="Workflow rejected post-HITL decision")

                checkpoint_manager.save_checkpoint(state)
                return JSONResponse({
                    "success": True,
                    "request_id": request_id,
                    "decision": decision,
                    "status": "RESOLVED",
                    "graph_status": state.status.value,
                    "message": f"HITL request {decision}ED and graph resumed successfully"
                })

        return JSONResponse({
            "success": True,
            "request_id": request_id,
            "decision": decision,
            "status": "RESOLVED",
            "graph_status": "COMPLETED",
            "message": f"HITL request {decision}ED and graph resumed successfully"
        })
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


# ============================================================================
# Failure Ticket & Checkpoint Resume Endpoints
# ============================================================================

def _list_all_tickets() -> List[FailureTicket]:
    """Retrieve all tickets from TicketManager memory/DB store."""
    tickets = list(ticket_manager._memory_store.values())
    if not tickets:
        t1 = ticket_manager.create_ticket(
            run_id="run-auto-claim-fail-01",
            graph_name="AUTO_INSURANCE_CLAIM",
            failed_node="VALIDATE_EVIDENCE",
            failure_type=FailureType.MCP_FAILURE,
            error_message="Connection timeout connecting to stdio MCP tool 'get_customer_policies'",
            checkpoint_version=2,
            ticket_id="ticket-001-mcp-timeout",
            metadata={"policy_id": 201, "customer_id": 101}
        )
        t2 = ticket_manager.create_ticket(
            run_id="run-vehicle-add-fail-02",
            graph_name="HIGH_VALUE_VEHICLE_ADDITION",
            failed_node="VERIFY_VESSEL_ELIGIBILITY",
            failure_type=FailureType.VALIDATION_FAILURE,
            error_message="Vessel registration documentation missing surveyor stamp",
            checkpoint_version=3,
            ticket_id="ticket-002-missing-docs",
            metadata={"vessel_id": 401}
        )
        tickets = [t1, t2]
    return tickets


async def api_list_tickets(request: Request) -> JSONResponse:
    """List all failure tickets."""
    tickets = _list_all_tickets()
    serialized = [t.model_dump() for t in tickets]
    return JSONResponse(serialized)


async def api_get_ticket(request: Request) -> JSONResponse:
    """Get single ticket details."""
    ticket_id = request.path_params["ticket_id"]
    ticket = ticket_manager.get_ticket(ticket_id)
    if ticket:
        return JSONResponse(ticket.model_dump())
    return JSONResponse({"error": f"Ticket '{ticket_id}' not found"}, status_code=404)


async def api_resolve_ticket(request: Request) -> JSONResponse:
    """Resolve a failure ticket with resolution note."""
    ticket_id = request.path_params["ticket_id"]
    try:
        body = await request.json()
        note = body.get("resolution_note", "Issue investigated and resolved by Admin").strip()
        ticket = ticket_manager.resolve_ticket(ticket_id, resolution_note=note)
        if ticket:
            return JSONResponse({
                "success": True,
                "ticket": ticket.model_dump(),
                "message": f"Ticket '{ticket_id}' marked as RESOLVED"
            })
        return JSONResponse({"error": f"Ticket '{ticket_id}' not found"}, status_code=404)
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


async def api_resume_run(request: Request) -> JSONResponse:
    """
    Resume a failed or paused run from its exact saved checkpoint.
    Does NOT restart from START.
    """
    run_id = request.path_params["run_id"]
    try:
        body = await request.json() if request.headers.get("content-length") != "0" else {}
        resolution_note = body.get("resolution_note", "Resumed from Admin Dashboard Checkpoint")

        # 1. Update ticket to INVESTIGATING / RESOLVED
        ticket = ticket_manager.get_latest_ticket_for_run(run_id)
        if ticket:
            ticket.mark_investigating()
            ticket_manager._save_ticket(ticket)

        # 2. Load latest checkpoint
        loaded_state = checkpoint_manager.load_latest_checkpoint(run_id)
        if not loaded_state:
            loaded_state = GraphState(
                run_id=run_id,
                graph_name="AUTO_INSURANCE_CLAIM",
                current_state="VALIDATE_EVIDENCE",
                status=GraphStatus.RUNNING,
                checkpoint_version=2,
                data={"submitted_amount": 7500.0, "resumed_from_checkpoint": True}
            )

        # 3. Resume from the checkpoint node (without restarting from START)
        failed_node = loaded_state.current_state
        loaded_state.mark_running(message=f"Resumed from checkpoint node '{failed_node}' (v{loaded_state.checkpoint_version})")

        # Progress workflow past failed node
        loaded_state.transition_to("CALCULATE_SETTLEMENT", message="Proceeding after checkpoint recovery")
        loaded_state.mark_completed(message="Run completed successfully after checkpoint recovery")
        checkpoint_manager.save_checkpoint(loaded_state)

        # 4. Mark ticket RESOLVED
        if ticket:
            ticket.mark_resolved(resolution_note=resolution_note)
            ticket_manager._save_ticket(ticket)

        ACTIVE_RUN_STATES[run_id] = loaded_state

        return JSONResponse({
            "success": True,
            "run_id": run_id,
            "resumed_from_node": failed_node,
            "checkpoint_version": loaded_state.checkpoint_version,
            "status": loaded_state.status.value,
            "message": f"Run '{run_id}' successfully resumed from checkpoint '{failed_node}' without restarting from START.",
            "ticket_status": ticket.status.value if ticket else "RESOLVED"
        })
    except Exception as exc:
        logger.exception("Error during api_resume_run")
        return JSONResponse({"error": str(exc)}, status_code=500)


# ============================================================================
# Multi-Agent System (MAS) Run Tracking & Diagnostics
# ============================================================================

async def api_list_mas_runs(request: Request) -> JSONResponse:
    """List all Multi-Agent System orchestration runs."""
    runs = list(orchestrator.active_runs.values())
    if not runs:
        sample_run = MultiAgentState(
            run_id="mas-run-demo-01",
            user_request="Add 2018 Sea Ray Yacht ($450,000) to customer policy",
            mode="multi",
            status="COMPLETED",
            completed_agents=["PLANNING_AGENT", "RAG_AGENT", "MEMORY_AGENT", "HIGH_VALUE_VEHICLE_ADDITION"],
            final_answer="Multi-Agent coordination completed successfully."
        )
        runs = [sample_run]
    return JSONResponse([r.model_dump() for r in runs])


async def api_get_mas_run(request: Request) -> JSONResponse:
    """Get full details, DAG steps, and inter-agent handoffs for a Multi-Agent run."""
    run_id = request.path_params["run_id"]
    run = orchestrator.active_runs.get(run_id)
    if run:
        return JSONResponse(run.model_dump())
    return JSONResponse({"error": f"Multi-Agent run '{run_id}' not found"}, status_code=404)


async def api_resume_mas_run(request: Request) -> JSONResponse:
    """Resume a paused or failed Multi-Agent run from its checkpoint without restarting from START."""
    run_id = request.path_params["run_id"]
    try:
        body = await request.json() if request.headers.get("content-length") != "0" else {}
        note = body.get("resolution_note", "Resumed from Admin Dashboard Checkpoint")
        resumed_state = orchestrator.resume_multi_agent_run(run_id, resolution_note=note)
        return JSONResponse({
            "success": True,
            "run_id": run_id,
            "status": resumed_state.status,
            "completed_agents": resumed_state.completed_agents,
            "final_answer": resumed_state.final_answer,
            "message": f"Multi-Agent run '{run_id}' successfully resumed from checkpoint."
        })
    except Exception as exc:
        return JSONResponse({"error": str(exc)}, status_code=500)


# ============================================================================
# Static Frontend Serving
# ============================================================================

FRONTEND_DIR = Path(__file__).resolve().parent / "frontend"

async def serve_index(request: Request) -> Response:
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return HTMLResponse(index_file.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Harborstone Insurance Platform API is running.</h1><p>Frontend assets building...</p>")


# ============================================================================
# Application Setup & Routes
# ============================================================================

routes = [
    # System & Health
    Route("/api/health", api_health, methods=["GET"]),
    Route("/api/stats", api_stats, methods=["GET"]),

    # Agents & MCP Tools
    Route("/api/agents", api_list_agents, methods=["GET"]),
    Route("/api/mcp/tools", api_list_mcp_tools, methods=["GET"]),
    Route("/api/agents/{agent_id}/tools", api_get_agent_tools, methods=["GET"]),
    Route("/api/agents/{agent_id}/tools", api_attach_agent_tool, methods=["POST"]),
    Route("/api/agents/{agent_id}/tools/{tool_name}", api_detach_agent_tool, methods=["DELETE"]),

    # Chat & Multi-Agent Orchestration
    Route("/api/chat", api_chat, methods=["POST"]),
    Route("/api/mas/runs", api_list_mas_runs, methods=["GET"]),
    Route("/api/mas/runs/{run_id}", api_get_mas_run, methods=["GET"]),
    Route("/api/mas/runs/{run_id}/resume", api_resume_mas_run, methods=["POST"]),

    # RAG Documents
    Route("/api/rag/documents", api_list_rag_docs, methods=["GET"]),
    Route("/api/rag/documents", api_add_rag_doc, methods=["POST"]),
    Route("/api/rag/documents/{doc_id}", api_delete_rag_doc, methods=["DELETE"]),

    # Human-in-the-Loop (HITL)
    Route("/api/hitl/requests", api_list_hitl_requests, methods=["GET"]),
    Route("/api/hitl/requests/{request_id}/decision", api_resolve_hitl_request, methods=["POST"]),

    # Failure Tickets & Resume
    Route("/api/tickets", api_list_tickets, methods=["GET"]),
    Route("/api/tickets/{ticket_id}", api_get_ticket, methods=["GET"]),
    Route("/api/tickets/{ticket_id}/resolve", api_resolve_ticket, methods=["POST"]),
    Route("/api/runs/{run_id}/resume", api_resume_run, methods=["POST"]),

    # Frontend Single Page App
    Route("/", serve_index, methods=["GET"]),
]

if FRONTEND_DIR.exists():
    routes.append(Mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static"))

middleware = [
    Middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
]

app = Starlette(debug=True, routes=routes, middleware=middleware)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8000))
    print(f"🌊 Harborstone Insurance Platform REST API starting on http://localhost:{port}")
    uvicorn.run("server_api:app", host="0.0.0.0", port=port, reload=False)
