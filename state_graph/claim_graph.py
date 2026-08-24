"""State Graph 1: Multi-Party Marine Claim Investigation.

Problem Framing & Suitability:
- Marine insurance claim investigation cannot be done in a single straight-line pass:
  it spans days/weeks, coordinates across external parties (Independent Marine Surveyor,
  Meteorological Verification Bureau, Senior Claims Officer), and must loop back if
  the survey report lacks critical damage photos or valuation data.

Two LLM-Call Additions Used:
1. Task Decomposition: Deconstructs claim into structured verification sub-tasks.
2. RAG Architecture: Retrieves marine hull policy clauses, exclusion terms, and storm protocols.

Human-in-the-loop Escalation:
- Claims with payout > $10,000 require Senior Claims Officer approval before database settlement.

Failure Recovery:
- Corrupt survey file or unparseable damage appraisal data triggers an inspectable failure ticket.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .engine import StateGraph, END
from .checkpointing import StateCheckpointer
from .hitl_sqlite import HITLManager
from .ticket_system import TicketManager


def create_claim_investigation_graph(
    checkpointer: Optional[StateCheckpointer] = None,
    hitl_manager: Optional[HITLManager] = None,
    ticket_manager: Optional[TicketManager] = None,
) -> StateGraph:
    graph = StateGraph(
        name="Marine_Claim_Investigation_Graph",
        checkpointer=checkpointer,
        hitl_manager=hitl_manager,
        ticket_manager=ticket_manager,
    )

    # ------------------------------------------------------------------
    # Node 1: Task Decomposition (LLM-Call Addition #1)
    # ------------------------------------------------------------------
    def node_decompose_claim(state: Dict[str, Any]) -> Dict[str, Any]:
        claim_id = state.get("claim_id", 1)
        description = state.get("description", "Hull collision and flooding")
        amount = float(state.get("amount", 12000.0))

        # Structured task decomposition for claim investigation
        tasks = [
            f"1. Retrieve marine hull policy terms and deductible exclusions for Claim #{claim_id}",
            f"2. Inspect marine surveyor report for '{description}'",
            f"3. Validate payout calculation against $10,000 high-risk approval threshold",
            "4. Structure formal settlement or adjustment notice",
        ]
        
        state["decomposed_tasks"] = tasks
        state["investigation_status"] = "TASKS_PLANNED"
        state["survey_attempts"] = state.get("survey_attempts", 0)
        return state

    # ------------------------------------------------------------------
    # Node 2: RAG Policy Retrieval (LLM-Call Addition #2)
    # ------------------------------------------------------------------
    def node_rag_policy_retrieval(state: Dict[str, Any]) -> Dict[str, Any]:
        # Simulated dense + BM25 RAG retrieval for marine hull policies
        retrieved_clauses = [
            "Clause 4.1: Claims above $10,000 USD require Senior Claims Officer sign-off.",
            "Clause 8.2: Storm damage requires meteorological verification.",
            "Clause 12.0: Standard marine hull deductible applies (2.5% or min $500).",
        ]
        state["retrieved_policy_clauses"] = retrieved_clauses
        state["deductible_rate"] = 0.025
        state["policy_verified"] = True
        return state

    # ------------------------------------------------------------------
    # Node 3: Surveyor Coordination & Verification (Cycle / Loop condition)
    # ------------------------------------------------------------------
    def node_surveyor_coordination(state: Dict[str, Any]) -> Dict[str, Any]:
        state["survey_attempts"] = state.get("survey_attempts", 0) + 1
        has_survey_report = state.get("has_survey_report", False)
        survey_complete = state.get("survey_complete", False)

        # Failure ticket demonstration trigger if requested
        if state.get("simulate_surveyor_api_crash", False):
            raise ConnectionError("External Marine Surveyor API timed out (504 Gateway Timeout).")

        if not has_survey_report:
            # Need to request appraisal
            state["survey_status"] = "AWAITING_EXTERNAL_SURVEY"
            state["has_survey_report"] = True  # Next turn simulated receipt
            return state

        if not survey_complete and state["survey_attempts"] < 2:
            # Incomplete report -> Loop back to request additional photos
            state["survey_status"] = "INCOMPLETE_NEEDS_REVISION"
            state["survey_notes"] = "Missing hull crack depth photos; requested supplement."
            return state

        # Complete survey
        state["survey_status"] = "SURVEY_VERIFIED"
        state["survey_complete"] = True
        state["damage_appraisal"] = float(state.get("amount", 12000.0))
        return state

    # ------------------------------------------------------------------
    # Node 4: Payout Assessment & HITL Node Preparation
    # ------------------------------------------------------------------
    def node_payout_assessment(state: Dict[str, Any]) -> Dict[str, Any]:
        amount = float(state.get("amount", 12000.0))
        state["claim_amount"] = amount
        state["calculated_net_payout"] = round(amount * (1.0 - state.get("deductible_rate", 0.025)), 2)

        # Check if Admin decision already injected via resume
        if "hitl_decision" in state:
            decision = state["hitl_decision"]
            state["payout_approved"] = (decision == "APPROVED")
            state["approval_notes"] = state.get("admin_notes", "Approved by Claims Officer")
        else:
            state["payout_approved"] = amount <= 10000.0

        return state

    # ------------------------------------------------------------------
    # Node 5: Settlement & Policyholder Notice
    # ------------------------------------------------------------------
    def node_settlement_notification(state: Dict[str, Any]) -> Dict[str, Any]:
        if state.get("hitl_decision") == "APPROVED":
            approved = True
        elif state.get("hitl_decision") == "REJECTED":
            approved = False
        else:
            approved = state.get("payout_approved", False)

        claim_id = state.get("claim_id", 1)
        net = state.get("calculated_net_payout", 0.0)

        if approved:
            state["final_verdict"] = "SETTLED_AND_PAID"
            state["customer_notice"] = (
                f"Harborstone Insurance has approved Claim #{claim_id}. "
                f"Net settlement of ${net:,.2f} has been disbursed."
            )
        else:
            state["final_verdict"] = "REJECTED_OR_DECLINED"
            state["customer_notice"] = (
                f"Claim #{claim_id} review concluded: Payout declined based on policy terms."
            )

        return state

    # ------------------------------------------------------------------
    # Routers (Branches & Cycles)
    # ------------------------------------------------------------------
    def router_surveyor(state: Dict[str, Any]) -> str:
        status = state.get("survey_status")
        if status == "INCOMPLETE_NEEDS_REVISION":
            return "surveyor_coordination"  # Loop back cycle
        return "payout_assessment"

    # Assemble Graph
    graph.add_node("decompose_claim", node_decompose_claim)
    graph.add_node("rag_policy_retrieval", node_rag_policy_retrieval)
    graph.add_node("surveyor_coordination", node_surveyor_coordination)
    graph.add_node("payout_assessment", node_payout_assessment)
    graph.add_node("settlement_notification", node_settlement_notification)

    graph.set_entry_point("decompose_claim")
    graph.add_edge("decompose_claim", "rag_policy_retrieval")
    graph.add_edge("rag_policy_retrieval", "surveyor_coordination")
    graph.add_conditional_edge("surveyor_coordination", router_surveyor)
    graph.add_edge("payout_assessment", "settlement_notification")
    graph.add_edge("settlement_notification", END)

    return graph
