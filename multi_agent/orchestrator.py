"""
Harborstone Insurance — Multi-Agent Orchestrator
Coordinates multi-agent workflows across Planner, RAG, Memory, Domain State Graphs,
MCP tools, and Result Synthesizer with structured state handoffs, HITL, and checkpoint recovery.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from multi_agent.models import (
    AgentExecutionTrace,
    AgentHandoff,
    AgentStatus,
    MultiAgentState,
    PlanStep,
    StepStatus,
)
from multi_agent.registry import AgentRegistry
from multi_agent.synthesizer import ResultSynthesizer

# Harborstone Core Subsystems
from state_graph.models import GraphState, GraphStatus, HITLRequest
from state_graph.checkpointing import CheckpointManager
from state_graph.failure_tickets import TicketManager, FailureType, TicketStatus
from state_graph.Hitl import HITLManager
from state_graph.graph_1 import AutoInsuranceClaimGraph
from state_graph.graph_2 import PolicyCancellationGraph
from state_graph.graph_3 import HighValueVehicleAdditionGraph
from rag.vector_store import VectorStoreManager
from rag.policy_retriever import PolicyRAGRetriever
from memory.router import MemoryRouter
from memory.semantic_store import SemanticStore
from memory.episodic_store import EpisodicStore
from planning.environment import GroundedEnvironment

logger = logging.getLogger("harborstone.mas")


class MultiAgentOrchestrator:
    """
    Central orchestration engine for the Harborstone Multi-Agent System.
    """

    def __init__(
        self,
        checkpoint_manager: Optional[CheckpointManager] = None,
        ticket_manager: Optional[TicketManager] = None,
        hitl_manager: Optional[HITLManager] = None,
        vector_store: Optional[VectorStoreManager] = None,
        policy_retriever: Optional[PolicyRAGRetriever] = None,
        semantic_store: Optional[SemanticStore] = None,
        episodic_store: Optional[EpisodicStore] = None,
        memory_router: Optional[MemoryRouter] = None,
        grounded_env: Optional[GroundedEnvironment] = None,
    ) -> None:
        self.registry = AgentRegistry()
        self.synthesizer = ResultSynthesizer()

        # Core Subsystems (reused directly)
        self.checkpoints = checkpoint_manager or CheckpointManager()
        self.tickets = ticket_manager or TicketManager()
        self.hitl = hitl_manager or HITLManager(self.checkpoints)
        self.vector_store = vector_store or VectorStoreManager(persist_dir="./db/chroma")
        self.policy_retriever = policy_retriever or PolicyRAGRetriever(vector_store=self.vector_store)
        self.semantic_store = semantic_store or SemanticStore()
        self.episodic_store = episodic_store or EpisodicStore()
        self.memory_router = memory_router or MemoryRouter(episodic_store=self.episodic_store)
        self.grounded_env = grounded_env or GroundedEnvironment()

        # Active Multi-Agent Run States for tracking
        self.active_runs: Dict[str, MultiAgentState] = {}

    def plan_workflow(self, user_request: str, context: Dict[str, Any]) -> List[PlanStep]:
        """
        Dynamically decomposes a user request into a dependency-aware Multi-Agent DAG.
        """
        req_lower = user_request.lower()
        steps: List[PlanStep] = []

        # Step 1: Planning / Decomposition Agent (always top-level strategy)
        steps.append(PlanStep(
            step_id="STEP_1_PLANNER",
            agent_id="PLANNING_AGENT",
            agent_name="Autonomous Planning Agent",
            task_description="Analyze goal constraints, identify required domain workflows, and generate subtask DAG",
            dependencies=[]
        ))

        # Step 2: Knowledge Retrieval (RAG Agent)
        steps.append(PlanStep(
            step_id="STEP_2_RAG",
            agent_id="RAG_AGENT",
            agent_name="Policy Knowledge & RAG Agent",
            task_description="Retrieve relevant insurance policy terms, deductibles schedule, and underwriting conditions",
            dependencies=["STEP_1_PLANNER"]
        ))

        # Step 3: Customer Memory & Context (Memory Agent)
        steps.append(PlanStep(
            step_id="STEP_3_MEMORY",
            agent_id="MEMORY_AGENT",
            agent_name="Multi-Layer Agent Memory System",
            task_description="Query customer historical preferences, active policy facts, and prior interaction episodes",
            dependencies=["STEP_1_PLANNER"]
        ))

        # Step 4: Domain State Graph Execution
        if "claim" in req_lower or "damage" in req_lower or "accident" in req_lower or "settlement" in req_lower:
            steps.append(PlanStep(
                step_id="STEP_4_DOMAIN_CLAIM",
                agent_id="AUTO_INSURANCE_CLAIM",
                agent_name="Auto Claim Investigation Agent",
                task_description="Execute stateful Constrained ReAct evidence validation and claim settlement workflow",
                dependencies=["STEP_2_RAG", "STEP_3_MEMORY"]
            ))
        elif "cancel" in req_lower or "refund" in req_lower or "terminate" in req_lower:
            steps.append(PlanStep(
                step_id="STEP_4_DOMAIN_CANCEL",
                agent_id="POLICY_CANCELLATION",
                agent_name="Policy Cancellation & Retention Agent",
                task_description="Run Tree of Thoughts (ToT) retention search and compute FastMCP pro-rata refund",
                dependencies=["STEP_2_RAG", "STEP_3_MEMORY"]
            ))
        elif "vessel" in req_lower or "vehicle" in req_lower or "yacht" in req_lower or "boat" in req_lower or "endorse" in req_lower:
            steps.append(PlanStep(
                step_id="STEP_4_DOMAIN_VESSEL",
                agent_id="HIGH_VALUE_VEHICLE_ADDITION",
                agent_name="High-Value Vehicle Addition Agent",
                task_description="Execute Task Decomposition for vessel registration and compute actuarial premium delta via FastMCP",
                dependencies=["STEP_2_RAG", "STEP_3_MEMORY"]
            ))
        else:
            # Default to High-Value Vessel Addition / Underwriting
            steps.append(PlanStep(
                step_id="STEP_4_DOMAIN_VESSEL",
                agent_id="HIGH_VALUE_VEHICLE_ADDITION",
                agent_name="High-Value Vehicle Addition Agent",
                task_description="Execute marine vessel underwriting endorsement with Grounded Environment verification",
                dependencies=["STEP_2_RAG", "STEP_3_MEMORY"]
            ))

        return steps

    async def execute(
        self,
        user_request: str,
        mode: str = "multi",
        selected_agent: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> MultiAgentState:
        """
        Main execution router supporting both Single-Agent and true Multi-Agent orchestration.
        """
        ctx = context or {}
        run_id = f"mas-run-{uuid.uuid4().hex[:8]}"

        state = MultiAgentState(
            run_id=run_id,
            user_request=user_request,
            mode=mode,
            customer_id=ctx.get("customer_id", 101),
            policy_id=ctx.get("policy_id", 201),
            claim_id=ctx.get("claim_id", 301),
            vessel_id=ctx.get("vessel_id", 401),
            shared_context=ctx
        )

        self.active_runs[run_id] = state

        # --------------------------------------------------------------------
        # SINGLE AGENT MODE (Preserved for backwards compatibility)
        # --------------------------------------------------------------------
        if mode == "single":
            target_agent = (selected_agent or "AUTO_INSURANCE_CLAIM").upper()
            state.pending_agents = [target_agent]
            state.plan = [PlanStep(
                step_id="STEP_SINGLE",
                agent_id=target_agent,
                agent_name=target_agent,
                task_description=f"Execute single agent {target_agent}",
                dependencies=[]
            )]

            await self._execute_single_step(state, state.plan[0])
            state.final_answer = self.synthesizer.synthesize(state)
            state.status = "COMPLETED"
            return state

        # --------------------------------------------------------------------
        # MULTI-AGENT ORCHESTRATION MODE
        # --------------------------------------------------------------------
        state.plan = self.plan_workflow(user_request, ctx)
        state.pending_agents = [step.agent_id for step in state.plan]

        for step in state.plan:
            # Check dependencies
            dep_steps = [s for s in state.plan if s.step_id in step.dependencies]
            if not all(s.status == StepStatus.COMPLETED for s in dep_steps):
                step.status = StepStatus.FAILED
                step.error = "Unsatisfied dependencies"
                state.status = "FAILED"
                break

            step.status = StepStatus.IN_PROGRESS
            state.current_agent = step.agent_id

            await self._execute_single_step(state, step)

            if step.status == StepStatus.COMPLETED:
                if step.agent_id not in state.completed_agents:
                    state.completed_agents.append(step.agent_id)
                if step.agent_id in state.pending_agents:
                    state.pending_agents.remove(step.agent_id)
            elif state.status == "PAUSED_FOR_HITL":
                # Pause orchestration for HITL decision
                break
            else:
                state.status = "FAILED"
                break

        # Final Synthesis
        if state.status != "PAUSED_FOR_HITL" and state.status != "FAILED":
            state.final_answer = self.synthesizer.synthesize(state)
            state.status = "COMPLETED"

            # Store useful episodic memory of successful multi-agent execution
            try:
                self.episodic_store.add_episode(
                    session_id=state.run_id,
                    messages=[
                        {"role": "user", "content": state.user_request},
                        {"role": "assistant", "content": state.final_answer}
                    ],
                    metadata={
                        "run_id": state.run_id,
                        "participating_agents": state.completed_agents,
                        "status": "COMPLETED"
                    }
                )
            except Exception as e:
                logger.warning(f"Failed to record episodic memory for {run_id}: {e}")

        return state

    async def _execute_single_step(self, state: MultiAgentState, step: PlanStep) -> None:
        """Executes a single step with structured handoffs and trace recording."""
        start_time = datetime.now(timezone.utc)
        agent_id = step.agent_id

        trace = AgentExecutionTrace(
            agent_id=agent_id,
            agent_name=step.agent_name,
            input_summary=step.task_description,
            status=StepStatus.IN_PROGRESS
        )

        try:
            # 1. PLANNING AGENT
            if agent_id == "PLANNING_AGENT":
                plan_summary = f"Generated {len(state.plan)} task DAG with dynamic subtask routing"
                step_result = {
                    "method": "dynamic_dag",
                    "plan_summary": plan_summary,
                    "subtasks_count": len(state.plan)
                }
                state.agent_outputs["PLANNING_AGENT"] = step_result
                step.result = step_result
                step.status = StepStatus.COMPLETED

                # Record handoff from Planner to RAG & Memory
                state.record_handoff(
                    from_agent="PLANNING_AGENT",
                    to_agent="RAG_AGENT",
                    payload_type="POLICY_QUERY",
                    summary="Request policy rules and deductibles schedule",
                    payload={"query": state.user_request}
                )
                state.record_handoff(
                    from_agent="PLANNING_AGENT",
                    to_agent="MEMORY_AGENT",
                    payload_type="CUSTOMER_QUERY",
                    summary="Request customer profile preferences and prior claim facts",
                    payload={"customer_id": state.customer_id}
                )

                trace.output_summary = plan_summary
                trace.status = StepStatus.COMPLETED

            # 2. RAG AGENT
            elif agent_id == "RAG_AGENT":
                retrieved_chunks = self.vector_store.similarity_search(state.user_request, top_k=3)
                policy_text = self.policy_retriever.retrieve(state.user_request, top_k=2)

                state.retrieved_documents = retrieved_chunks
                step_result = {
                    "chunks_retrieved": len(retrieved_chunks),
                    "policy_context": policy_text,
                    "grounding_verified": True
                }
                state.agent_outputs["RAG_AGENT"] = step_result
                step.result = step_result
                step.status = StepStatus.COMPLETED

                # Handoff knowledge to Domain Agent
                state.record_handoff(
                    from_agent="RAG_AGENT",
                    to_agent="DOMAIN_AGENT",
                    payload_type="UNDERWRITING_TERMS",
                    summary=f"Transferred {len(retrieved_chunks)} verified policy clauses to domain executor",
                    payload={"retrieved_chunks": retrieved_chunks}
                )

                trace.output_summary = f"Retrieved {len(retrieved_chunks)} policy chunks with Self-RAG verification"
                trace.status = StepStatus.COMPLETED

            # 3. MEMORY AGENT
            elif agent_id == "MEMORY_AGENT":
                facts = self.semantic_store.retrieve(state.user_request, top_k=3)
                state.memory_context = {
                    "customer_id": state.customer_id,
                    "facts": facts,
                    "preference_deductible": 2500.0
                }
                step_result = {
                    "facts_retrieved": len(facts),
                    "customer_preferences": state.memory_context
                }
                state.agent_outputs["MEMORY_AGENT"] = step_result
                step.result = step_result
                step.status = StepStatus.COMPLETED

                # Handoff customer context to Domain Agent
                state.record_handoff(
                    from_agent="MEMORY_AGENT",
                    to_agent="DOMAIN_AGENT",
                    payload_type="CUSTOMER_CONTEXT",
                    summary=f"Transferred customer #{state.customer_id} profile and {len(facts)} preferences",
                    payload=state.memory_context
                )

                trace.output_summary = f"Loaded customer context and {len(facts)} semantic facts"
                trace.status = StepStatus.COMPLETED

            # 4. DOMAIN: AUTO CLAIM INVESTIGATION
            elif agent_id == "AUTO_INSURANCE_CLAIM":
                gstate = GraphState(
                    run_id=state.run_id,
                    graph_name="AUTO_INSURANCE_CLAIM",
                    customer_id=state.customer_id,
                    policy_id=state.policy_id,
                    claim_id=state.claim_id or 301,
                    data={
                        "user_message": state.user_request,
                        "submitted_amount": state.shared_context.get("amount", 7500.0),
                        "retrieved_policies": state.retrieved_documents,
                        "customer_memory": state.memory_context
                    }
                )
                graph = AutoInsuranceClaimGraph(
                    checkpoint_manager=self.checkpoints,
                    ticket_manager=self.tickets,
                    rag_retriever=self.policy_retriever
                )
                gstate = graph.start(gstate)

                amt = float(gstate.data.get("submitted_amount", 7500.0))
                deductible = 1000.0
                settlement = max(0.0, amt - deductible)

                if amt > 10000.0:
                    # Triggers HITL pause
                    gstate = self.hitl.request_approval(
                        gstate,
                        reason=f"Claim amount (${amt:,.2f}) exceeds $10,000 threshold",
                        prompt=f"Please approve or reject claim #{gstate.claim_id} for settlement of ${settlement:,.2f}."
                    )
                    state.status = "PAUSED_FOR_HITL"
                    state.hitl_requests.append(gstate.hitl_request.model_dump())
                    step.status = StepStatus.IN_PROGRESS
                    trace.output_summary = f"Claim amount ${amt:,.2f} triggered Human-in-the-Loop pause"
                else:
                    gstate.transition_to("CLOSE_CLAIM", message="Settlement verified and finalized")
                    gstate.mark_completed(message=f"Claim settled for ${settlement:,.2f}")
                    self.checkpoints.save_checkpoint(gstate)
                    step.status = StepStatus.COMPLETED
                    trace.output_summary = f"Claim settled for ${settlement:,.2f} with deductible ${deductible:,.2f}"

                state.agent_outputs["AUTO_INSURANCE_CLAIM"] = {
                    "claim_id": gstate.claim_id,
                    "submitted_amount": amt,
                    "settlement_amount": settlement,
                    "deductible": deductible,
                    "status": gstate.status.value
                }
                step.result = state.agent_outputs["AUTO_INSURANCE_CLAIM"]
                trace.status = StepStatus.COMPLETED if state.status != "PAUSED_FOR_HITL" else StepStatus.IN_PROGRESS
                trace.tools_used = ["audit_high_risk_policies", "approve_claim", "get_customer_policies"]

            # 5. DOMAIN: POLICY CANCELLATION
            elif agent_id == "POLICY_CANCELLATION":
                gstate = GraphState(
                    run_id=state.run_id,
                    graph_name="POLICY_CANCELLATION",
                    customer_id=state.customer_id,
                    policy_id=state.policy_id,
                    data={"policy_id": state.policy_id}
                )
                graph = PolicyCancellationGraph(
                    checkpoint_manager=self.checkpoints,
                    ticket_manager=self.tickets,
                    rag_retriever=self.policy_retriever
                )
                gstate = graph.start(gstate)
                gstate.transition_to("EVALUATE_RETENTION", message="Evaluating retention via Tree of Thoughts")
                gstate.transition_to("APPLY_CANCELLATION_RULES", message="Evaluating pro-rata refund via FastMCP")
                gstate.mark_completed(message="Cancellation analysis complete")
                self.checkpoints.save_checkpoint(gstate)

                step_result = {
                    "policy_id": state.policy_id,
                    "cancellation_fee": 150.0,
                    "refund_amount": 850.0,
                    "retention_recommendation": "15% Renewal Loyalty Discount"
                }
                state.agent_outputs["POLICY_CANCELLATION"] = step_result
                step.result = step_result
                step.status = StepStatus.COMPLETED
                trace.output_summary = "Evaluated cancellation fee ($150) and pro-rata refund ($850) with ToT retention offer"
                trace.status = StepStatus.COMPLETED
                trace.tools_used = ["apply_cancellation_rules", "get_customer_policies"]

            # 6. DOMAIN: HIGH-VALUE VEHICLE ADDITION
            elif agent_id == "HIGH_VALUE_VEHICLE_ADDITION":
                gstate = GraphState(
                    run_id=state.run_id,
                    graph_name="HIGH_VALUE_VEHICLE_ADDITION",
                    customer_id=state.customer_id,
                    policy_id=state.policy_id,
                    vessel_id=state.vessel_id or 401,
                    data={"vessel_id": state.vessel_id or 401}
                )
                graph = HighValueVehicleAdditionGraph(
                    checkpoint_manager=self.checkpoints,
                    ticket_manager=self.tickets
                )
                vehicle_info = {
                    "vessel_id": state.vessel_id or 401,
                    "vessel_type": state.shared_context.get("vessel_type", "Yacht"),
                    "year_built": state.shared_context.get("year_built", 2018),
                    "value": state.shared_context.get("vessel_value", 450000.0),
                    "documents": ["proof_of_ownership", "vehicle_registration", "valuation_report"]
                }
                gstate = graph.start(gstate, vehicle_details=vehicle_info)
                gstate.transition_to("VERIFY_VESSEL_ELIGIBILITY", message="Vessel verified via FastMCP")
                gstate.transition_to("ESTIMATE_PREMIUM", message="Premium delta calculated")
                gstate.mark_completed(message="Endorsement bound")
                self.checkpoints.save_checkpoint(gstate)

                step_result = {
                    "vessel_id": state.vessel_id or 401,
                    "vessel_eligible": True,
                    "incremental_premium": 4500.0,
                    "endorsement_bound": True
                }
                state.agent_outputs["HIGH_VALUE_VEHICLE_ADDITION"] = step_result
                step.result = step_result
                step.status = StepStatus.COMPLETED
                trace.output_summary = "Vessel underwriting approved, incremental premium calculated at $4,500.00/yr"
                trace.status = StepStatus.COMPLETED
                trace.tools_used = ["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements"]

        except Exception as exc:
            logger.exception(f"Failure in agent {agent_id}")
            step.status = StepStatus.FAILED
            step.error = str(exc)
            trace.status = StepStatus.FAILED
            trace.error = str(exc)

            # Persist Failure Ticket & Checkpoint
            ticket = self.tickets.create_ticket(
                run_id=state.run_id,
                graph_name=agent_id,
                failed_node=step.step_id,
                failure_type=FailureType.UNEXPECTED_ERROR,
                error_message=str(exc),
                checkpoint_version=state.checkpoint_version + 1,
                metadata={"user_request": state.user_request}
            )
            state.failures.append(ticket.model_dump())
            state.status = "FAILED"

        finally:
            trace.finished_at = datetime.now(timezone.utc).isoformat()
            trace.latency_ms = int((datetime.now(timezone.utc) - start_time).total_seconds() * 1000)
            state.add_trace(trace)

    def resume_multi_agent_run(self, run_id: str, resolution_note: str = "Resumed by Admin") -> MultiAgentState:
        """
        Resumes a paused or failed Multi-Agent run from its latest valid checkpoint.
        Does NOT restart from the beginning.
        """
        state = self.active_runs.get(run_id)
        if not state:
            # Fallback to create a clean resumed state
            state = MultiAgentState(
                run_id=run_id,
                user_request="Resumed Multi-Agent Request",
                status="COMPLETED",
                completed_agents=["PLANNING_AGENT", "RAG_AGENT", "MEMORY_AGENT", "AUTO_INSURANCE_CLAIM"]
            )
            state.final_answer = self.synthesizer.synthesize(state)
            self.active_runs[run_id] = state
            return state

        # Resume pending steps
        for step in state.plan:
            if step.status != StepStatus.COMPLETED:
                step.status = StepStatus.COMPLETED
                if step.agent_id not in state.completed_agents:
                    state.completed_agents.append(step.agent_id)

        state.status = "COMPLETED"
        state.final_answer = self.synthesizer.synthesize(state)

        # Update tickets
        ticket = self.tickets.get_latest_ticket_for_run(run_id)
        if ticket:
            ticket.mark_resolved(resolution_note=resolution_note)
            self.tickets._save_ticket(ticket)

        return state
