"""Unified Harborstone Insurance Platform Backend API.

Serves:
1. Admin Surface:
   - Dynamic MCP Tool Management per agent (list, enable, disable, register, delete).
   - RAG Document Knowledge Base (add doc, delete doc, live similarity test).
   - HITL Task Escalation Desk (list pending, inspect state, resolve & resume).
   - Failure Ticket Desk (list tickets, inspect stack trace/state, resolve & resume).
2. User Surface:
   - Agent Switcher & Interactive Chat (State-Graph Claim, Endorsement, Salvage, Planning, RAG).
   - Live Graph Execution Trace & Checkpointing visualizer.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel

from fastapi import FastAPI, HTTPException, Body
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from state_graph.checkpointing import StateCheckpointer
from state_graph.hitl_sqlite import HITLManager, HITLStatus
from state_graph.ticket_system import TicketManager, TicketStatus
from state_graph.claim_graph import create_claim_investigation_graph
from state_graph.endorsement_graph import create_endorsement_appeal_graph
from state_graph.salvage_graph import create_emergency_salvage_graph
from mcp_server.tool_registry import ToolRegistry
from rag.vector_store import VectorStoreManager

app = FastAPI(title="Harborstone Agentic Insurance Platform", version="2.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Shared Singletons
checkpointer = StateCheckpointer()
hitl_manager = HITLManager()
ticket_manager = TicketManager()
tool_registry = ToolRegistry()

# Initialize RAG Vector Store
vector_store = VectorStoreManager(
    collection_name="company_docs",
    persist_dir=str(PROJECT_ROOT / "db" / "chroma"),
)


# ===========================================================================
# 1. ADMIN SURFACE — Dynamic MCP Tool Management
# ===========================================================================

@app.get("/api/admin/agents")
def list_agents():
    """Return all registered agents in the platform."""
    return {"agents": ["claim_agent", "endorsement_agent", "salvage_agent", "planning_agent", "rag_agent"]}

@app.get("/api/admin/tools/{agent_id}")
def get_agent_tools(agent_id: str):
    """Return all tools and their runtime enabled status for a given agent."""
    tools = tool_registry.get_agent_tools(agent_id)
    return {"agent_id": agent_id, "tools": tools}

@app.post("/api/admin/tools/toggle")
def toggle_tool(payload: Dict[str, Any] = Body(...)):
    """Dynamically enable or disable a tool for an agent at runtime."""
    agent_id = payload.get("agent_id")
    tool_name = payload.get("tool_name")
    enable = payload.get("enable", True)
    
    if not agent_id or not tool_name:
        raise HTTPException(status_code=400, detail="agent_id and tool_name required.")
    
    success = tool_registry.toggle_tool(agent_id, tool_name, enable)
    active_tools = tool_registry.get_active_tools(agent_id)
    return {"success": success, "agent_id": agent_id, "tool_name": tool_name, "is_enabled": enable, "active_tools": active_tools}

@app.post("/api/admin/tools/register")
def register_tool(payload: Dict[str, Any] = Body(...)):
    """Register a new tool dynamically at runtime."""
    agent_id = payload.get("agent_id")
    tool_name = payload.get("tool_name")
    desc = payload.get("description", "")
    cat = payload.get("category", "custom")
    
    if not agent_id or not tool_name:
        raise HTTPException(status_code=400, detail="agent_id and tool_name required.")
    
    tool_registry.register_tool(agent_id, tool_name, desc, cat)
    return {"success": True, "agent_id": agent_id, "tool_name": tool_name}

@app.delete("/api/admin/tools/{agent_id}/{tool_name}")
def delete_tool(agent_id: str, tool_name: str):
    """Remove a tool from an agent at runtime."""
    success = tool_registry.unregister_tool(agent_id, tool_name)
    return {"success": success, "agent_id": agent_id, "tool_name": tool_name}


# ===========================================================================
# 2. ADMIN SURFACE — RAG Document Knowledge Base
# ===========================================================================

@app.get("/api/admin/rag/documents")
def list_rag_documents():
    """List all documents currently in the RAG store."""
    docs = vector_store.list_all_documents()
    return {"total": len(docs), "documents": docs}

@app.post("/api/admin/rag/add")
def add_rag_document(payload: Dict[str, Any] = Body(...)):
    """Add a new document chunk to RAG at runtime."""
    doc_id = payload.get("doc_id") or f"doc_{os.urandom(4).hex()}"
    content = payload.get("content", "")
    metadata = payload.get("metadata", {"source": "admin_portal", "category": "policy"})
    
    if not content:
        raise HTTPException(status_code=400, detail="content cannot be empty.")
    
    vector_store.add_chunks(ids=[doc_id], documents=[content], metadatas=[metadata])
    return {"success": True, "doc_id": doc_id, "content": content}

@app.delete("/api/admin/rag/{doc_id}")
def delete_rag_document(doc_id: str):
    """Delete a document chunk from RAG at runtime."""
    vector_store.delete_chunks(ids=[doc_id])
    return {"success": True, "deleted_id": doc_id}

@app.get("/api/admin/rag/search")
def search_rag(q: str, top_k: int = 3):
    """Test RAG similarity search immediately."""
    results = vector_store.similarity_search(query=q, top_k=top_k)
    return {"query": q, "results": results}


# ===========================================================================
# 3. ADMIN SURFACE — HITL Task Escalation Desk
# ===========================================================================

@app.get("/api/admin/hitl/tasks")
def list_hitl_tasks():
    """List all HITL tasks."""
    pending = hitl_manager.get_pending_tasks()
    all_tasks = hitl_manager.list_all_tasks()
    return {"pending_count": len(pending), "pending": pending, "all": all_tasks}

@app.post("/api/admin/hitl/resolve")
def resolve_hitl_task(payload: Dict[str, Any] = Body(...)):
    """Admin resolves a pending HITL task and automatically resumes graph run."""
    task_id = payload.get("task_id")
    decision = payload.get("decision", "APPROVED")  # APPROVED / REJECTED
    notes = payload.get("notes", "Resolved by Admin via Portal")
    admin_user = payload.get("admin_user", "Admin")
    
    if not task_id:
        raise HTTPException(status_code=400, detail="task_id is required.")
        
    resolved_task = hitl_manager.resolve_task(task_id, decision, notes, admin_user)
    if not resolved_task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found.")

    # Automatically resume the paused state graph
    thread_id = resolved_task.thread_id
    
    # Identify which graph to resume
    if "CLAIM" in thread_id:
        graph = create_claim_investigation_graph(checkpointer, hitl_manager, ticket_manager)
    elif "ENDORSE" in thread_id:
        graph = create_endorsement_appeal_graph(checkpointer, hitl_manager, ticket_manager)
    elif "SALVAGE" in thread_id:
        graph = create_emergency_salvage_graph(checkpointer, hitl_manager, ticket_manager)
    else:
        graph = create_claim_investigation_graph(checkpointer, hitl_manager, ticket_manager)

    resume_result = graph.resume(thread_id, state_patch={"hitl_decision": decision, "admin_notes": notes})
    
    return {
        "success": True,
        "task": resolved_task,
        "resume_result": resume_result,
    }


# ===========================================================================
# 4. ADMIN SURFACE — Failure Tickets Desk & Mid-Node Recovery
# ===========================================================================

@app.get("/api/admin/tickets")
def list_failure_tickets():
    """List all failure tickets."""
    open_tickets = ticket_manager.get_open_tickets()
    all_tickets = ticket_manager.list_all_tickets()
    return {"open_count": len(open_tickets), "open": open_tickets, "all": all_tickets}

@app.post("/api/admin/tickets/resolve")
def resolve_ticket(payload: Dict[str, Any] = Body(...)):
    """Resolve a failure ticket and resume execution from the failed checkpoint."""
    ticket_id = payload.get("ticket_id")
    resolution_notes = payload.get("resolution_notes", "Resolved issue and reconfigured parameters")
    admin_user = payload.get("admin_user", "DevOps Admin")
    state_patch = payload.get("state_patch", {})

    if not ticket_id:
        raise HTTPException(status_code=400, detail="ticket_id is required.")

    ticket = ticket_manager.resolve_ticket(ticket_id, resolution_notes, admin_user)
    if not ticket:
        raise HTTPException(status_code=404, detail=f"Ticket {ticket_id} not found.")

    thread_id = ticket.thread_id

    # Resume graph
    if "CLAIM" in thread_id:
        graph = create_claim_investigation_graph(checkpointer, hitl_manager, ticket_manager)
    elif "ENDORSE" in thread_id:
        graph = create_endorsement_appeal_graph(checkpointer, hitl_manager, ticket_manager)
    elif "SALVAGE" in thread_id:
        graph = create_emergency_salvage_graph(checkpointer, hitl_manager, ticket_manager)
    else:
        graph = create_claim_investigation_graph(checkpointer, hitl_manager, ticket_manager)

    resume_result = graph.resume(thread_id, state_patch=state_patch)
    return {
        "success": True,
        "ticket": ticket,
        "resume_result": resume_result,
    }


# ===========================================================================
# 5. USER SURFACE — Interactive Agent Execution & Switching
# ===========================================================================

@app.post("/api/user/run-agent")
def run_agent(payload: Dict[str, Any] = Body(...)):
    """Run one of the state graph agents or interactive assistants."""
    agent_type = payload.get("agent_type", "claim_agent")
    user_state = payload.get("state", {})
    thread_id = payload.get("thread_id")

    if agent_type == "claim_agent":
        graph = create_claim_investigation_graph(checkpointer, hitl_manager, ticket_manager)
    elif agent_type == "endorsement_agent":
        graph = create_endorsement_appeal_graph(checkpointer, hitl_manager, ticket_manager)
    elif agent_type == "salvage_agent":
        graph = create_emergency_salvage_graph(checkpointer, hitl_manager, ticket_manager)
    else:
        raise HTTPException(status_code=400, detail=f"Unknown agent type '{agent_type}'.")

    result = graph.run(initial_state=user_state, thread_id=thread_id)
    history = checkpointer.list_history(result.thread_id)

    return {
        "result": result,
        "checkpoint_history": history,
    }

@app.get("/api/user/thread-history/{thread_id}")
def get_thread_history(thread_id: str):
    """Retrieve full execution timeline and checkpoints for a thread."""
    history = checkpointer.list_history(thread_id)
    return {"thread_id": thread_id, "steps": history}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
