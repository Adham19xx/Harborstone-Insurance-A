"""State Graph Execution Engine for Harborstone Marine Insurance.

Core Features:
- Supports cyclic graphs, branching, and multi-turn waiting states.
- Automatic durable checkpointing after every node transition.
- Explicit HITL pause and resumption on Admin action.
- Automatic failure isolation into inspectable tickets.
- Resume from exact checkpoint without re-running earlier completed nodes.
"""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from .checkpointing import StateCheckpointer
from .hitl_sqlite import HITLManager, HITLStatus
from .ticket_system import TicketManager, TicketStatus

END = "__END__"


class GraphStatus(str, Enum):
    COMPLETED = "COMPLETED"
    PAUSED_FOR_HITL = "PAUSED_FOR_HITL"
    FAILED_TICKET_OPENED = "FAILED_TICKET_OPENED"
    IN_PROGRESS = "IN_PROGRESS"


@dataclass
class GraphRunResult:
    thread_id: str
    status: GraphStatus
    state: Dict[str, Any]
    current_node: str
    step_index: int
    executed_nodes: List[str] = field(default_factory=list)
    hitl_task_id: Optional[str] = None
    ticket_id: Optional[str] = None
    error_message: Optional[str] = None
    latency_s: float = 0.0


class StateGraph:
    """State Graph Runner with Checkpointing, Cycles, HITL and Failure Recovery."""

    def __init__(
        self,
        name: str,
        checkpointer: Optional[StateCheckpointer] = None,
        hitl_manager: Optional[HITLManager] = None,
        ticket_manager: Optional[TicketManager] = None,
    ):
        self.name = name
        self.nodes: Dict[str, Callable[[Dict[str, Any]], Dict[str, Any]]] = {}
        self.edges: Dict[str, str] = {}
        self.conditional_edges: Dict[str, Callable[[Dict[str, Any]], str]] = {}
        self.entry_point: Optional[str] = None
        
        self.checkpointer = checkpointer or StateCheckpointer()
        self.hitl_manager = hitl_manager or HITLManager()
        self.ticket_manager = ticket_manager or TicketManager()

    def add_node(self, name: str, fn: Callable[[Dict[str, Any]], Dict[str, Any]]) -> StateGraph:
        self.nodes[name] = fn
        return self

    def set_entry_point(self, name: str) -> StateGraph:
        if name not in self.nodes:
            raise ValueError(f"Entry node '{name}' is not registered.")
        self.entry_point = name
        return self

    def add_edge(self, from_node: str, to_node: str) -> StateGraph:
        self.edges[from_node] = to_node
        return self

    def add_conditional_edge(
        self,
        from_node: str,
        router_fn: Callable[[Dict[str, Any]], str],
    ) -> StateGraph:
        self.conditional_edges[from_node] = router_fn
        return self

    def run(
        self,
        initial_state: Dict[str, Any],
        thread_id: Optional[str] = None,
        max_steps: int = 25,
    ) -> GraphRunResult:
        """Execute graph from entry point."""
        if not self.entry_point:
            raise ValueError(f"State graph '{self.name}' has no entry point defined.")

        thread_id = thread_id or f"TH-{uuid.uuid4().hex[:8].upper()}"
        state = dict(initial_state)
        current_node = self.entry_point
        step_index = 0
        executed_nodes: List[str] = []
        t0 = time.perf_counter()

        # Save initial state checkpoint (Step 0)
        self.checkpointer.save(thread_id, step_index, "__START__", state, status="IN_PROGRESS")

        return self._execute_loop(thread_id, state, current_node, step_index, executed_nodes, t0, max_steps)

    def resume(
        self,
        thread_id: str,
        state_patch: Optional[Dict[str, Any]] = None,
        max_steps: int = 25,
    ) -> GraphRunResult:
        """Resume execution from the exact latest checkpoint."""
        latest = self.checkpointer.get_latest(thread_id)
        if not latest:
            raise ValueError(f"No persisted checkpoint found for thread '{thread_id}'.")

        state = dict(latest["state"])
        if state_patch:
            state.update(state_patch)

        step_index = latest["step_index"]
        last_node = latest["node_name"]
        executed_nodes: List[str] = [last_node] if last_node != "__START__" else []
        t0 = time.perf_counter()

        # Determine next node from last checkpointed node
        if last_node == "__START__":
            current_node = self.entry_point  # type: ignore
        else:
            current_node = self._next_node(last_node, state)

        if current_node == END or not current_node:
            self.checkpointer.save(thread_id, step_index + 1, END, state, status="COMPLETED")
            return GraphRunResult(
                thread_id=thread_id,
                status=GraphStatus.COMPLETED,
                state=state,
                current_node=END,
                step_index=step_index + 1,
                executed_nodes=executed_nodes,
                latency_s=round(time.perf_counter() - t0, 3),
            )

        return self._execute_loop(thread_id, state, current_node, step_index, executed_nodes, t0, max_steps)

    def _next_node(self, current_node: str, state: Dict[str, Any]) -> str:
        if current_node in self.conditional_edges:
            return self.conditional_edges[current_node](state)
        elif current_node in self.edges:
            return self.edges[current_node]
        return END

    def _execute_loop(
        self,
        thread_id: str,
        state: Dict[str, Any],
        current_node: str,
        step_index: int,
        executed_nodes: List[str],
        t0: float,
        max_steps: int,
    ) -> GraphRunResult:
        while current_node != END and step_index < max_steps:
            step_index += 1
            executed_nodes.append(current_node)
            node_fn = self.nodes.get(current_node)

            if not node_fn:
                raise ValueError(f"Node '{current_node}' has no execution function.")

            # --- Execute Node with Failure Protection ---
            try:
                state = node_fn(state)
            except Exception as exc:
                # Unplanned mid-node failure -> Persist checkpoint & Open Failure Ticket
                self.checkpointer.save(thread_id, step_index, current_node, state, status="FAILED")
                ticket = self.ticket_manager.create_ticket(
                    thread_id=thread_id,
                    node_name=current_node,
                    error=exc,
                    checkpoint_step=step_index,
                    state_snapshot=state,
                )
                return GraphRunResult(
                    thread_id=thread_id,
                    status=GraphStatus.FAILED_TICKET_OPENED,
                    state=state,
                    current_node=current_node,
                    step_index=step_index,
                    executed_nodes=executed_nodes,
                    ticket_id=ticket.ticket_id,
                    error_message=str(exc),
                    latency_s=round(time.perf_counter() - t0, 3),
                )

            # --- Persist state after successful transition ---
            self.checkpointer.save(thread_id, step_index, current_node, state, status="IN_PROGRESS")

            # --- Check for Human-In-The-Loop Escalation Condition ---
            hitl_req = self.hitl_manager.check_hitl_required(current_node, state)
            if hitl_req:
                task_id = self.hitl_manager.create_task(
                    thread_id=thread_id,
                    node_name=current_node,
                    reason=hitl_req["reason"],
                    condition_type=hitl_req["condition_type"],
                    amount=hitl_req["amount"],
                    context_snapshot=state,
                )
                self.checkpointer.save(thread_id, step_index, current_node, state, status="PAUSED_FOR_HITL")
                return GraphRunResult(
                    thread_id=thread_id,
                    status=GraphStatus.PAUSED_FOR_HITL,
                    state=state,
                    current_node=current_node,
                    step_index=step_index,
                    executed_nodes=executed_nodes,
                    hitl_task_id=task_id,
                    latency_s=round(time.perf_counter() - t0, 3),
                )

            # Determine next node (Direct edge or Conditional branch)
            current_node = self._next_node(current_node, state)

        # Graph reached completion
        self.checkpointer.save(thread_id, step_index, END, state, status="COMPLETED")
        return GraphRunResult(
            thread_id=thread_id,
            status=GraphStatus.COMPLETED,
            state=state,
            current_node=END,
            step_index=step_index,
            executed_nodes=executed_nodes,
            latency_s=round(time.perf_counter() - t0, 3),
        )
