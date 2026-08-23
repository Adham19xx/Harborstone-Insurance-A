"""
Harborstone Insurance — Multi-Agent System (MAS) Models & Shared State
Defines typed schemas for Agent Registry, Agent Handoffs, Multi-Agent Execution State,
and DAG Plan Steps.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    WAITING_DEPENDENCY = "WAITING_DEPENDENCY"
    PAUSED_FOR_HITL = "PAUSED_FOR_HITL"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class StepStatus(str, Enum):
    PENDING = "PENDING"
    IN_PROGRESS = "IN_PROGRESS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class AgentDescriptor(BaseModel):
    """Metadata describing a registered agent in the Harborstone MAS."""
    agent_id: str
    name: str
    category: str
    description: str
    capabilities: List[str] = Field(default_factory=list)
    input_schema: Dict[str, str] = Field(default_factory=dict)
    output_schema: Dict[str, str] = Field(default_factory=dict)
    available_tools: List[str] = Field(default_factory=list)
    status: AgentStatus = AgentStatus.IDLE


class AgentHandoff(BaseModel):
    """Structured data handoff from one specialized agent to another."""
    handoff_id: str = Field(default_factory=lambda: f"ho-{uuid.uuid4().hex[:6]}")
    from_agent: str
    to_agent: str
    payload_type: str
    summary: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class AgentExecutionTrace(BaseModel):
    """Detailed record of an individual agent execution within a multi-agent run."""
    trace_id: str = Field(default_factory=lambda: f"tr-{uuid.uuid4().hex[:6]}")
    agent_id: str
    agent_name: str
    started_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    finished_at: Optional[str] = None
    status: StepStatus = StepStatus.IN_PROGRESS
    input_summary: str = ""
    output_summary: str = ""
    tools_used: List[str] = Field(default_factory=list)
    parent_agent: Optional[str] = None
    handoff_to: Optional[str] = None
    error: Optional[str] = None
    latency_ms: int = 0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class PlanStep(BaseModel):
    """One task node in the Multi-Agent DAG execution plan."""
    step_id: str
    agent_id: str
    agent_name: str
    task_description: str
    dependencies: List[str] = Field(default_factory=list)
    status: StepStatus = StepStatus.PENDING
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class MultiAgentState(BaseModel):
    """
    Central shared execution state for Multi-Agent runs.
    Passed between Planner, RAG, Memory, Domain Agents, and Synthesizer.
    """
    run_id: str = Field(default_factory=lambda: f"mas-run-{uuid.uuid4().hex[:8]}")
    user_request: str
    mode: str = "multi"  # "single" or "multi"
    customer_id: Optional[int] = 101
    policy_id: Optional[int] = 201
    claim_id: Optional[int] = None
    vessel_id: Optional[int] = None

    # DAG Plan & Execution Progress
    plan: List[PlanStep] = Field(default_factory=list)
    current_agent: Optional[str] = None
    completed_agents: List[str] = Field(default_factory=list)
    pending_agents: List[str] = Field(default_factory=list)

    # Shared Context & Knowledge Accumulation
    shared_context: Dict[str, Any] = Field(default_factory=dict)
    retrieved_documents: List[Dict[str, Any]] = Field(default_factory=list)
    memory_context: Dict[str, Any] = Field(default_factory=dict)
    agent_outputs: Dict[str, Any] = Field(default_factory=dict)
    mcp_results: List[Dict[str, Any]] = Field(default_factory=list)

    # Inter-Agent Handoffs & Traces
    handoffs: List[AgentHandoff] = Field(default_factory=list)
    traces: List[AgentExecutionTrace] = Field(default_factory=list)

    # Recovery, HITL, & Final Output
    checkpoint_version: int = 0
    failures: List[Dict[str, Any]] = Field(default_factory=list)
    hitl_requests: List[Dict[str, Any]] = Field(default_factory=list)
    final_answer: Optional[str] = None
    status: str = "RUNNING"  # RUNNING, PAUSED_FOR_HITL, COMPLETED, FAILED

    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def record_handoff(
        self,
        from_agent: str,
        to_agent: str,
        payload_type: str,
        summary: str,
        payload: Dict[str, Any],
    ) -> AgentHandoff:
        """Record a structured handoff between two agents."""
        ho = AgentHandoff(
            from_agent=from_agent,
            to_agent=to_agent,
            payload_type=payload_type,
            summary=summary,
            payload=payload,
        )
        self.handoffs.append(ho)
        self.updated_at = datetime.now(timezone.utc).isoformat()
        return ho

    def add_trace(self, trace: AgentExecutionTrace) -> None:
        """Add an execution trace."""
        self.traces.append(trace)
        self.updated_at = datetime.now(timezone.utc).isoformat()
