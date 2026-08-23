"""
Harborstone Insurance — Agent Registry
Maintains centralized metadata, input/output contracts, and capabilities
for every specialized agent in the Multi-Agent System.
"""

from __future__ import annotations

from typing import Dict, List, Optional
from multi_agent.models import AgentDescriptor, AgentStatus


class AgentRegistry:
    """
    Central catalog of all available specialized agents in Harborstone.
    Provides lookup, validation, and capability-based agent discovery.
    """

    def __init__(self) -> None:
        self._agents: Dict[str, AgentDescriptor] = {}
        self._register_default_agents()

    def _register_default_agents(self) -> None:
        """Populate the registry with the real agents present in the codebase."""
        agents = [
            AgentDescriptor(
                agent_id="PLANNING_AGENT",
                name="Autonomous Planning Agent",
                category="Planning & Decomposition",
                description="Decomposes high-level insurance requests into acyclic DAGs and dispatches subtasks to specialized algorithms (PS, ToT, Grounded LATS, Self-Refine).",
                capabilities=[
                    "task_decomposition",
                    "dag_generation",
                    "actuarial_planning",
                    "tradeoff_analysis",
                    "grounded_evaluation"
                ],
                input_schema={"goal": "str", "context": "dict", "method": "str"},
                output_schema={"plan": "list[dict]", "subtask_routing": "dict", "estimated_risk": "float"},
                available_tools=["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements", "apply_cancellation_rules"],
                status=AgentStatus.IDLE
            ),
            AgentDescriptor(
                agent_id="RAG_AGENT",
                name="Policy Knowledge & RAG Agent",
                category="Knowledge Retrieval & Grounding",
                description="Retrieves underwriting terms, deductibles, coverage rules, and clause guidelines using hybrid dense vector search + BM25 with Self-RAG verification.",
                capabilities=[
                    "policy_knowledge",
                    "underwriting_rules_lookup",
                    "deductibles_retrieval",
                    "clause_verification",
                    "groundedness_check"
                ],
                input_schema={"query": "str", "top_k": "int", "filter": "dict"},
                output_schema={"retrieved_chunks": "list[dict]", "relevant_clauses": "list[str]", "verification_score": "float"},
                available_tools=[],
                status=AgentStatus.IDLE
            ),
            AgentDescriptor(
                agent_id="MEMORY_AGENT",
                name="Multi-Layer Agent Memory System",
                category="Memory & Context",
                description="Retrieves customer profile facts, previous interaction preferences, and historical episodes from short-term buffer and consolidated semantic stores.",
                capabilities=[
                    "customer_context",
                    "preference_retrieval",
                    "episodic_history",
                    "fact_consolidation",
                    "session_tracking"
                ],
                input_schema={"query": "str", "customer_id": "int", "importance": "float"},
                output_schema={"customer_facts": "list[str]", "relevant_episodes": "list[dict]", "routing_decision": "str"},
                available_tools=[],
                status=AgentStatus.IDLE
            ),
            AgentDescriptor(
                agent_id="AUTO_INSURANCE_CLAIM",
                name="Auto Insurance Claim Investigation Agent",
                category="State Graph Domain Agent",
                description="Stateful ReAct workflow that validates accident photos, police reports, and repair estimates, assesses claim coverage, and calculates settlements.",
                capabilities=[
                    "claim_investigation",
                    "evidence_validation",
                    "damage_assessment",
                    "settlement_calculation",
                    "hitl_claim_routing"
                ],
                input_schema={"claim_id": "int", "policy_id": "int", "submitted_amount": "float", "evidence": "dict"},
                output_schema={"settlement_amount": "float", "deductible_applied": "float", "approved": "bool", "state": "str"},
                available_tools=["audit_high_risk_policies", "approve_claim", "get_customer_policies"],
                status=AgentStatus.IDLE
            ),
            AgentDescriptor(
                agent_id="POLICY_CANCELLATION",
                name="Policy Cancellation & Retention Agent",
                category="State Graph Domain Agent",
                description="Stateful Tree of Thoughts workflow that computes pro-rata policy refunds and administrative fees ($150) while searching candidate retention incentives.",
                capabilities=[
                    "cancellation_evaluation",
                    "prorata_refund_calculation",
                    "retention_incentives",
                    "tot_discount_search"
                ],
                input_schema={"policy_id": "int", "customer_id": "int", "cancellation_reason": "str"},
                output_schema={"refund_amount": "float", "cancellation_fee": "float", "retention_offer": "dict"},
                available_tools=["apply_cancellation_rules", "get_customer_policies"],
                status=AgentStatus.IDLE
            ),
            AgentDescriptor(
                agent_id="HIGH_VALUE_VEHICLE_ADDITION",
                name="High-Value Vehicle Addition Agent",
                category="State Graph Domain Agent",
                description="Stateful Task Decomposition and ReAct workflow for adding yachts/boats, validating surveyor valuations and registration, and issuing policy endorsements.",
                capabilities=[
                    "vehicle_addition",
                    "vessel_underwriting",
                    "survey_validation",
                    "premium_delta_calculation"
                ],
                input_schema={"vessel_id": "int", "policy_id": "int", "vessel_details": "dict"},
                output_schema={"vessel_eligible": "bool", "incremental_premium": "float", "endorsement_bound": "bool"},
                available_tools=["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements"],
                status=AgentStatus.IDLE
            ),
        ]
        for ag in agents:
            self._agents[ag.agent_id] = ag

    def get_agent(self, agent_id: str) -> Optional[AgentDescriptor]:
        """Retrieve an agent descriptor by its identifier."""
        return self._agents.get(agent_id.upper())

    def list_agents(self) -> List[AgentDescriptor]:
        """Return all registered agents."""
        return list(self._agents.values())

    def find_agents_by_capability(self, capability: str) -> List[AgentDescriptor]:
        """Find agents possessing a specific capability."""
        return [
            ag for ag in self._agents.values()
            if capability.lower() in [c.lower() for c in ag.capabilities]
        ]
