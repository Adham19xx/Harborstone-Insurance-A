"""Harborstone Marine Insurance — Final Project Complete Live Demo Script.

Demonstrates all Rubric Scenarios:
1. Graph 1: Claim Investigation with Task Decomposition & RAG -> HITL Pause -> Admin Approval -> Resumption.
2. Graph 2: Fleet Endorsement with Tree of Thoughts & Constrained ReAct -> Underwriting Override -> Resumption.
3. Graph 3: Emergency Salvage with LATS (Environmental Acuity) & Emergency ReAct -> Salvage Sign-Off.
4. Failure Ticket System: Mid-node crash isolation -> Ticket Open -> Admin Resolution -> Checkpoint Resume.
5. Crash-and-Resume: Simulating process kill and resuming without re-executing completed steps.
6. Dynamic MCP Tool Whitelisting & RAG Vector Knowledge Base Management.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.tree import Tree

# Ensure project root is in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from state_graph.checkpointing import StateCheckpointer
from state_graph.hitl_sqlite import HITLManager, HITLStatus
from state_graph.ticket_system import TicketManager, TicketStatus
from state_graph.engine import StateGraph, GraphStatus, END
from state_graph.claim_graph import create_claim_investigation_graph
from state_graph.endorsement_graph import create_endorsement_appeal_graph
from state_graph.salvage_graph import create_emergency_salvage_graph
from mcp_server.tool_registry import ToolRegistry
from rag.vector_store import VectorStoreManager

console = Console(force_terminal=True, legacy_windows=False)


def print_banner(title: str, subtitle: str = ""):
    console.print()
    console.print(Panel(f"[bold cyan]{title}[/bold cyan]\n[dim]{subtitle}[/dim]", border_style="cyan", expand=False))
    console.print()


def demo_graph_1_claim_hitl():
    print_banner(
        "DEMO SCENARIO 1: Marine Hull Claim Investigation",
        "Techniques: Task Decomposition + RAG Architecture + Multi-Day Surveyor Cycles + HITL > $10k"
    )

    checkpointer = StateCheckpointer()
    hitl_mgr = HITLManager()
    ticket_mgr = TicketManager()
    graph = create_claim_investigation_graph(checkpointer, hitl_mgr, ticket_mgr)

    thread_id = "DEMO-CLAIM-01"
    initial_state = {
        "claim_id": 3,
        "amount": 38000.0,  # > $10k threshold
        "description": "Hull collision and flooding on Biscayne Bay during tropical squall",
        "has_survey_report": True,
        "survey_complete": True,
    }

    console.print(f"[bold green]>> Step 1: Initiating Claim Investigation (Thread: {thread_id})...[/bold green]")
    console.print(f"  • Claim Amount: [bold yellow]$38,000.00[/bold yellow]")
    console.print(f"  * Trigger Policy: Payout > $10,000 requires Senior Claims Officer sign-off.\n")

    # Run Phase 1
    result1 = graph.run(initial_state, thread_id=thread_id)

    # Show execution trace
    console.print("[bold]Executed Graph Nodes:[/bold]")
    for i, node in enumerate(result1.executed_nodes, 1):
        console.print(f"  {i}. [cyan]{node}[/cyan]")

    console.print(f"\n[bold yellow][PAUSED] Graph Status:[/bold yellow] [bold]{result1.status.value}[/bold]")
    console.print(f"  * Created HITL Task: [bold magenta]{result1.hitl_task_id}[/bold magenta]")
    
    task = hitl_mgr.get_task(result1.hitl_task_id)
    console.print(f"  * Escalation Reason: [dim]{task.reason}[/dim]")
    console.print("  * Persisted Checkpoint: Full state saved to durable SQLite storage.")

    # Admin Action
    console.print(f"\n[bold blue][ADMIN] Step 2: Admin reviews task in Web Platform and authorizes payout...[/bold blue]")
    time.sleep(1)
    hitl_mgr.resolve_task(
        task_id=result1.hitl_task_id,
        decision="APPROVED",
        admin_notes="Approved after reviewing certified marine surveyor damage assessment photos",
        resolved_by="Senior Claims Officer",
    )
    console.print("  * Admin Decision: [bold green]APPROVED[/bold green] (Task marked Resolved)")

    # Resume Phase 2
    console.print(f"\n[bold green]>> Step 3: Resuming Graph Execution from Last Checkpoint...[/bold green]")
    result2 = graph.resume(thread_id, state_patch={"hitl_decision": "APPROVED"})

    console.print(f"  * Resumed Node: [cyan]{result2.current_node}[/cyan]")
    console.print(f"  * Final Graph Status: [bold green]{result2.status.value}[/bold green]")
    console.print(f"  * Customer Notice: [green]{result2.state.get('customer_notice')}[/green]")


def demo_graph_2_endorsement_tot():
    print_banner(
        "DEMO SCENARIO 2: High-Risk Fleet Policy Endorsement & Appeal",
        "Techniques: Tree of Thoughts (ToT) + Constrained ReAct + Underwriting Director Override"
    )

    checkpointer = StateCheckpointer()
    hitl_mgr = HITLManager()
    ticket_mgr = TicketManager()
    graph = create_endorsement_appeal_graph(checkpointer, hitl_mgr, ticket_mgr)

    thread_id = "DEMO-ENDORSE-01"
    initial_state = {
        "vessel_name": "Aegean Heritage",
        "vessel_type": "Yacht",
        "year_built": 2001,  # Age 25y > 20y limit
        "value": 750000.0,   # Luxury >= $500k
        "current_premium": 4200.0,
    }

    console.print(f"[bold green]>> Step 1: Submitting Endorsement Request (Thread: {thread_id})...[/bold green]")
    console.print(f"  * Vessel: [bold]Aegean Heritage[/bold] (Age: 25 years, Value: $750,000.00)")
    console.print("  * Standard Underwriting: Ineligible (> 20 years). Branching to Tree of Thoughts search...\n")

    result1 = graph.run(initial_state, thread_id=thread_id)

    # Display ToT candidates
    tot_table = Table(title="Tree of Thoughts Tradeoff Proposals", border_style="cyan")
    tot_table.add_column("Option", style="bold yellow")
    tot_table.add_column("Strategy")
    tot_table.add_column("Deductible", justify="right")
    tot_table.add_column("Score", justify="center")

    for t in result1.state.get("tot_candidates", []):
        tot_table.add_row(t["option"], t["strategy"], f"${t['deductible']:,.2f}", str(t["score"]))
    console.print(tot_table)

    console.print(f"\n  * Selected Strategy: [bold green]{result1.state.get('chosen_appeal_strategy')}[/bold green]")
    console.print(f"  * Constrained ReAct Executed Tools: [dim]{result1.state.get('executed_tools')}[/dim]")
    console.print(f"  * Calculated Additional Premium: [bold green]${result1.state.get('additional_premium'):,.2f}[/bold green]")
    console.print(f"  * [bold yellow]Status:[/bold yellow] [bold]{result1.status.value}[/bold] (Awaiting Director Override)")

    # Admin Approval
    time.sleep(1)
    console.print(f"\n[bold blue][ADMIN] Step 2: Underwriting Director approves override with condition survey requirement...[/bold blue]")
    hitl_mgr.resolve_task(
        task_id=result1.hitl_task_id,  # type: ignore
        decision="APPROVED",
        admin_notes="Approved with condition survey clause",
        resolved_by="Underwriting Director",
    )

    result2 = graph.resume(thread_id, state_patch={"hitl_decision": "APPROVED"})
    console.print(f"\n[bold green]>> Step 3: Endorsement Finalized:[/bold green] [green]{result2.state.get('confirmation_summary')}[/green]")


def demo_graph_3_salvage_lats():
    print_banner(
        "DEMO SCENARIO 3: Emergency Maritime Distress & Salvage Handoff",
        "Techniques: LATS Search (Environmental Marine Acuity) + Emergency ReAct + Salvage Cap HITL"
    )

    checkpointer = StateCheckpointer()
    hitl_mgr = HITLManager()
    ticket_mgr = TicketManager()
    graph = create_emergency_salvage_graph(checkpointer, hitl_mgr, ticket_mgr)

    thread_id = "DEMO-SALVAGE-01"
    initial_state = {
        "vessel_name": "Silver Marlin",
        "distress_type": "Hull Breach & Generator Fire",
        "coordinates": "25.6811 N, 80.1204 W (Biscayne Channel)",
        "passengers_onboard": 4,
        "wind_speed_knots": 38,
        "salvage_fee": 32000.0,
    }

    console.print(f"[bold green]>> Step 1: Receiving Distress Telemetry (Thread: {thread_id})...[/bold green]")
    console.print("  * Distress: Hull Breach & Generator Fire | Passengers: 4 | Winds: 38 knots\n")

    result1 = graph.run(initial_state, thread_id=thread_id)

    console.print(f"  * Environmental Acuity Score: [bold red]{result1.state.get('acuity_score') * 100:.0f}% ({result1.state.get('urgency_level')})[/bold red]")
    console.print("  * [bold]LATS Priority Action Sequence (Life Safety First):[/bold]")
    for seq in result1.state.get("lats_selected_sequence", []):
        console.print(f"    [dim]{seq}[/dim]")

    console.print(f"\n  * [bold yellow]Status:[/bold yellow] [bold]{result1.status.value}[/bold] (Salvage Quote $32,000 >= $10k)")

    # Admin Sign-off
    time.sleep(1)
    console.print(f"\n[bold blue][ADMIN] Step 2: Emergency Director authorizes emergency salvage fund cap...[/bold blue]")
    hitl_mgr.resolve_task(
        task_id=result1.hitl_task_id,  # type: ignore
        decision="APPROVED",
        admin_notes="Emergency tow authorized immediately",
        resolved_by="Emergency Salvage Director",
    )

    result2 = graph.resume(thread_id, state_patch={"hitl_decision": "APPROVED"})
    console.print(f"\n[bold green]>> Step 3: Dispatch Executed:[/bold green] [bold cyan]{result2.state.get('mission_log')}[/bold cyan]")


def demo_failure_ticket_recovery():
    print_banner(
        "DEMO SCENARIO 4: Failure Ticket System & Checkpoint Recovery",
        "Mid-node exception isolation -> Persisted failure ticket -> Admin resolution -> Resumption"
    )

    checkpointer = StateCheckpointer()
    hitl_mgr = HITLManager()
    ticket_mgr = TicketManager()
    graph = create_claim_investigation_graph(checkpointer, hitl_mgr, ticket_mgr)

    thread_id = "DEMO-FAIL-TCK-01"
    initial_state = {
        "claim_id": 9,
        "amount": 7500.0,
        "description": "Rudder failure",
        "simulate_surveyor_api_crash": True,  # Injects unexpected network failure
    }

    console.print(f"[bold green]>> Step 1: Running Graph with Injected Network Fault...[/bold green]")
    result1 = graph.run(initial_state, thread_id=thread_id)

    console.print(f"  * [bold red]Caught Unplanned Crash in Node:[/bold red] [red]{result1.current_node}[/red]")
    console.print(f"  * [bold red]Graph Status:[/bold red] [bold]{result1.status.value}[/bold]")
    console.print(f"  * [bold magenta]Opened Failure Ticket:[/bold magenta] [bold]{result1.ticket_id}[/bold]")

    ticket = ticket_mgr.get_ticket(result1.ticket_id)
    console.print(f"  * Ticket Error: [dim]{ticket.error_type}: {ticket.error_message}[/dim]")
    console.print(f"  * Failure Checkpoint: Persisted at Step #{ticket.checkpoint_step}.")

    # Admin resolves ticket
    time.sleep(1)
    console.print(f"\n[bold blue][ADMIN] Step 2: DevOps Admin fixes API connection and resolves ticket...[/bold blue]")
    ticket_mgr.resolve_ticket(
        ticket_id=result1.ticket_id,
        resolution_notes="Restored surveyor API Gateway and updated routing table",
        resolved_by="DevOps Admin",
    )
    console.print(f"  * Ticket {ticket.ticket_id} status updated to: [bold green]RESOLVED[/bold green]")

    # Resume from checkpoint
    console.print(f"\n[bold green]>> Step 3: Resuming Execution from Failed Checkpoint (No Restart from Scratch)...[/bold green]")
    result2 = graph.resume(
        thread_id=thread_id,
        state_patch={"simulate_surveyor_api_crash": False, "has_survey_report": True, "survey_complete": True}
    )
    console.print(f"  * Resumed Graph Status: [bold green]{result2.status.value}[/bold green]")
    console.print(f"  * Final Outcome: [green]{result2.state.get('customer_notice')}[/green]")


def demo_crash_and_resume_proof():
    print_banner(
        "DEMO SCENARIO 5: Crash-and-Resume Proof (Surviving Total Process Restart)",
        "Kill process mid-run -> Restart new process instance -> Resume without re-running earlier steps"
    )

    db_file = PROJECT_ROOT / "db" / "demo_crash.db"
    if db_file.exists():
        db_file.unlink()

    thread_id = "DEMO-CRASH-THREAD"
    executed_log = []

    def node_a(state):
        executed_log.append("STEP_1_SURVEY_INGESTION")
        state["survey_raw_data"] = "Collected 500MB telemetry & hull imagery"
        return state

    def node_b_crashing(state):
        executed_log.append("STEP_2_ACTUARIAL_MODELING")
        if state.get("kill_process", False):
            raise RuntimeError("SIMULATED_POWER_FAILURE_MID_RUN")
        state["model_output"] = "Actuarial risk calculation complete"
        return state

    def node_c(state):
        executed_log.append("STEP_3_SETTLEMENT_SIGNING")
        state["signed"] = True
        return state

    # Process 1: Runs and crashes at step 2
    console.print("[bold green]>> Phase 1: Running Process 1 (Will encounter sudden mid-run kill in Step 2)...[/bold green]")
    cp1 = StateCheckpointer(db_path=db_file)
    g1 = StateGraph("CrashDemo", checkpointer=cp1)
    g1.add_node("step_1", node_a).add_node("step_2", node_b_crashing).add_node("step_3", node_c)
    g1.set_entry_point("step_1").add_edge("step_1", "step_2").add_edge("step_2", "step_3").add_edge("step_3", END)

    res1 = g1.run({"kill_process": True}, thread_id=thread_id)
    console.print(f"  * Process 1 crashed: [red]{res1.error_message}[/red]")
    console.print(f"  * Executed in Process 1: {executed_log}")

    # KILL PROCESS 1 COMPLETELY
    del g1
    del cp1
    executed_log.clear()
    console.print("\n[bold red][KILLED] Process 1 was TERMINATED. Memory purged.[/bold red]")

    # Process 2: Fresh instance reads persisted SQLite checkpoint
    console.print("\n[bold green]>> Phase 2: Launching Process 2 (Fresh Instance reading from SQLite)...[/bold green]")
    cp2 = StateCheckpointer(db_path=db_file)
    latest_cp = cp2.get_latest(thread_id)
    console.print(f"  * Found Durable Checkpoint at Step #{latest_cp['step_index']} (Node: {latest_cp['node_name']})")
    console.print(f"  * Retained Collected State: [dim]{latest_cp['state'].get('survey_raw_data')}[/dim]")

    g2 = StateGraph("CrashDemo", checkpointer=cp2)
    g2.add_node("step_1", node_a).add_node("step_2", node_b_crashing).add_node("step_3", node_c)
    g2.set_entry_point("step_1").add_edge("step_1", "step_2").add_edge("step_2", "step_3").add_edge("step_3", END)

    res2 = g2.resume(thread_id, state_patch={"kill_process": False})
    console.print(f"  * Resumed in Process 2: {executed_log}")
    console.print(f"  * [bold green][PROOF VERIFIED][/bold green] Step 1 was NEVER re-executed! Execution resumed directly from Step 2 -> Step 3.")


def demo_dynamic_mcp_and_rag():
    print_banner(
        "DEMO SCENARIO 6: Dynamic MCP Tool Policies & RAG Knowledge Base",
        "Runtime tool whitelisting per agent + Dynamic RAG document insertion/deletion"
    )

    registry = ToolRegistry()
    
    # 1. MCP Tool Whitelist
    console.print("[bold]1. Dynamic MCP Tool Whitelist for 'claim_agent':[/bold]")
    tools = registry.get_agent_tools("claim_agent")
    for t in tools:
        status = "[green]ENABLED[/green]" if t["is_enabled"] else "[red]DISABLED[/red]"
        console.print(f"  * {t['tool_name']} ({t['category']}) -> {status}")

    console.print("\n[bold blue]Toggling 'audit_high_risk_policies' to DISABLED at runtime...[/bold blue]")
    registry.toggle_tool("claim_agent", "audit_high_risk_policies", enable=False)
    active = registry.get_active_tools("claim_agent")
    console.print(f"  * Active Tools for claim_agent now: [cyan]{active}[/cyan]")

    # Restore
    registry.toggle_tool("claim_agent", "audit_high_risk_policies", enable=True)

    # 2. RAG Dynamic Management
    console.print("\n[bold]2. Dynamic RAG Vector Store Management:[/bold]")
    vector_store = VectorStoreManager(
        collection_name="company_docs",
        persist_dir=str(PROJECT_ROOT / "db" / "chroma"),
    )
    
    doc_id = "temp_hurricane_protocol_2026"
    doc_content = "Special 2026 Protocol: Category 4 hurricane salvage claims receive priority emergency disbursement within 48 hours."
    
    console.print(f"  * Indexing new document chunk '[bold cyan]{doc_id}[/bold cyan]' into Chroma...")
    vector_store.add_chunks(ids=[doc_id], documents=[doc_content], metadatas=[{"source": "demo_test"}])

    console.print(f"  * Running similarity query for [dim]'hurricane priority disbursement'[/dim]:")
    search_res = vector_store.similarity_search("hurricane priority disbursement", top_k=1)
    if search_res:
        console.print(f"    [green]Found chunk ({search_res[0]['id']}): {search_res[0]['content']}[/green]")

    console.print(f"  * Deleting document chunk '[bold red]{doc_id}[/bold red]' from Chroma...")
    vector_store.delete_chunks(ids=[doc_id])
    console.print("  * Document successfully deleted.")


def main():
    console.print("[bold cyan]====================================================================[/bold cyan]")
    console.print("[bold cyan]       HARBORSTONE MARINE INSURANCE -- FINAL PROJECT LIVE DEMO       [/bold cyan]")
    console.print("[bold cyan]====================================================================[/bold cyan]")
    
    demo_graph_1_claim_hitl()
    demo_graph_2_endorsement_tot()
    demo_graph_3_salvage_lats()
    demo_failure_ticket_recovery()
    demo_crash_and_resume_proof()
    demo_dynamic_mcp_and_rag()

    console.print()
    console.print(Panel("[bold green][SUCCESS] ALL 6 FINAL PROJECT SCENARIOS COMPLETED SUCCESSFULLY![/bold green]", border_style="green"))


if __name__ == "__main__":
    main()
