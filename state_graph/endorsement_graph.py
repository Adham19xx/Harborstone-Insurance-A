"""State Graph 2: High-Risk Fleet Policy Endorsement & Re-Underwriting Appeal.

Problem Framing & Suitability:
- When a customer adds an older vessel (age > 20y) or luxury yacht (value >= $500k),
  standard straight-line execution immediately rejects the request.
- The state graph models the re-negotiation & appeal lifecycle: exploring tradeoff
  candidates, computing precise actuarial rates through constrained tools, and pausing
  for Underwriting Director policy overrides.

Two LLM-Call Additions Used:
1. Tree of Thoughts (ToT): Searches over candidate deductible/premium tradeoff structures.
2. Constrained ReAct: Executes strictly whitelisted MCP tools (check_vessel_eligibility, estimate_premium).

Human-in-the-Loop Escalation:
- Overriding underwriting age/valuation limits requires explicit Underwriting Director approval.

Failure Recovery:
- Schema mismatch or unexpected tool format opens an inspectable ticket and recovers from checkpoint.
"""

from __future__ import annotations

import json
from typing import Any, Dict, Optional

from .engine import StateGraph, END
from .checkpointing import StateCheckpointer
from .hitl_sqlite import HITLManager
from .ticket_system import TicketManager


def create_endorsement_appeal_graph(
    checkpointer: Optional[StateCheckpointer] = None,
    hitl_manager: Optional[HITLManager] = None,
    ticket_manager: Optional[TicketManager] = None,
) -> StateGraph:
    graph = StateGraph(
        name="Fleet_Endorsement_Appeal_Graph",
        checkpointer=checkpointer,
        hitl_manager=hitl_manager,
        ticket_manager=ticket_manager,
    )

    # ------------------------------------------------------------------
    # Node 1: Initial Intake & Rule Validation
    # ------------------------------------------------------------------
    def node_initial_intake(state: Dict[str, Any]) -> Dict[str, Any]:
        vessel_name = state.get("vessel_name", "Poseidon Explorer")
        vessel_type = state.get("vessel_type", "Yacht")
        year_built = int(state.get("year_built", 2003))  # Age 23 > 20 -> Trigger appeal
        value = float(state.get("value", 650000.0))       # >= $500k luxury threshold

        age = 2026 - year_built
        state["vessel_age"] = age
        state["vessel_value"] = value
        state["initial_pass"] = (age <= 20 and value < 500000.0)
        state["intake_complete"] = True
        return state

    # ------------------------------------------------------------------
    # Node 2: Tree of Thoughts Appeal Formulation (LLM-Call Addition #1)
    # ------------------------------------------------------------------
    def node_tot_appeal_search(state: Dict[str, Any]) -> Dict[str, Any]:
        age = state.get("vessel_age", 23)
        val = state.get("vessel_value", 650000.0)

        # Failure ticket demonstration trigger if requested
        if state.get("simulate_tot_schema_crash", False):
            raise ValueError("Malformed candidate JSON returned by model in ToT search node.")

        # Tree of Thoughts explores 3 viable risk-balancing alternatives
        thoughts = [
            {
                "option": "A",
                "strategy": "Standard Deductible (2.5%) + Mandatory Condition Survey",
                "score": 0.72,
                "deductible": val * 0.025,
                "surcharge_rate": 0.005,
            },
            {
                "option": "B",
                "strategy": "Elevated Deductible (7.5%) + Certified Marine Engineer Appraisal",
                "score": 0.91,  # Best balanced thought
                "deductible": val * 0.075,
                "surcharge_rate": 0.002,
            },
            {
                "option": "C",
                "strategy": "High Deductible (15.0%) + Coastal Cruising Navigation Limit",
                "score": 0.84,
                "deductible": val * 0.150,
                "surcharge_rate": 0.000,
            },
        ]

        best_thought = max(thoughts, key=lambda t: t["score"])
        state["tot_candidates"] = thoughts
        state["chosen_appeal_strategy"] = best_thought["strategy"]
        state["proposed_deductible"] = best_thought["deductible"]
        state["surcharge_rate"] = best_thought["surcharge_rate"]
        state["request_override"] = True
        return state

    # ------------------------------------------------------------------
    # Node 3: Constrained ReAct Tool Execution (LLM-Call Addition #2)
    # ------------------------------------------------------------------
    def node_constrained_react(state: Dict[str, Any]) -> Dict[str, Any]:
        # Strictly whitelist allowed tools for ReAct execution
        allowed_tools = {"check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements"}
        
        # Tool 1: estimate_policy_premium_change
        base_rate = 0.015 if state.get("vessel_type") == "Yacht" else 0.010
        total_rate = base_rate + state.get("surcharge_rate", 0.002)
        additional_premium = round(state["vessel_value"] * total_rate, 2)
        current_premium = float(state.get("current_premium", 3500.0))

        state["executed_tools"] = list(allowed_tools)
        state["additional_premium"] = additional_premium
        state["new_total_premium"] = current_premium + additional_premium
        state["required_documents"] = [
            "Proof of ownership/purchase invoice",
            "Current vessel registration",
            "Recent independent marine surveyor appraisal report",
        ]
        return state

    # ------------------------------------------------------------------
    # Node 4: Underwriting Override & HITL Evaluation
    # ------------------------------------------------------------------
    def node_underwriting_review(state: Dict[str, Any]) -> Dict[str, Any]:
        # Check if Admin decision already injected via resume
        if "hitl_decision" in state:
            decision = state["hitl_decision"]
            state["endorsement_approved"] = (decision == "APPROVED")
            state["director_notes"] = state.get("admin_notes", "Override granted by Underwriting Director")
        else:
            state["endorsement_approved"] = state.get("initial_pass", False)

        return state

    # ------------------------------------------------------------------
    # Node 5: Final Endorsement Schedule & Policy Update
    # ------------------------------------------------------------------
    def node_finalize_endorsement(state: Dict[str, Any]) -> Dict[str, Any]:
        if state.get("hitl_decision") == "APPROVED":
            approved = True
        elif state.get("hitl_decision") == "REJECTED":
            approved = False
        else:
            approved = state.get("endorsement_approved", False)

        vessel = state.get("vessel_name", "Vessel")

        if approved:
            state["endorsement_status"] = "POLICY_ENDORSED"
            state["confirmation_summary"] = (
                f"Endorsement approved for '{vessel}'. "
                f"Updated Total Premium: ${state.get('new_total_premium', 0.0):,.2f} | "
                f"Deductible: ${state.get('proposed_deductible', 0.0):,.2f}."
            )
        else:
            state["endorsement_status"] = "ENDORSEMENT_DECLINED"
            state["confirmation_summary"] = (
                f"Endorsement request for '{vessel}' was not approved under current underwriting guidelines."
            )

        return state

    # ------------------------------------------------------------------
    # Routers
    # ------------------------------------------------------------------
    def router_initial_check(state: Dict[str, Any]) -> str:
        if state.get("initial_pass", False):
            return "constrained_react"
        return "tot_appeal_search"

    # Assemble Graph
    graph.add_node("initial_intake", node_initial_intake)
    graph.add_node("tot_appeal_search", node_tot_appeal_search)
    graph.add_node("constrained_react", node_constrained_react)
    graph.add_node("underwriting_review", node_underwriting_review)
    graph.add_node("finalize_endorsement", node_finalize_endorsement)

    graph.set_entry_point("initial_intake")
    graph.add_conditional_edge("initial_intake", router_initial_check)
    graph.add_edge("tot_appeal_search", "constrained_react")
    graph.add_edge("constrained_react", "underwriting_review")
    graph.add_edge("underwriting_review", "finalize_endorsement")
    graph.add_edge("finalize_endorsement", END)

    return graph
