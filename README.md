# Harborstone Insurance — Agentic AI Platform

An experimental platform built around a fictional marine insurance company, **Harborstone Insurance**. It demonstrates how to combine several core building blocks of an AI agent system on top of a real relational database:

- A **Model Context Protocol (MCP) server** that exposes insurance data and actions safely to an LLM (tools, resources, and prompts) instead of granting direct SQL access.
- Four **RAG (Retrieval-Augmented Generation) architectures** — Naive, Hybrid (dense + BM25), Agentic (multi-hop), and Self-RAG verification — plus an evaluation harness to compare them.
- A multi-layer **agent memory system** — short-term transcript, scratchpad, episodic store, semantic store, and an LLM-driven consolidation layer.
- A **context-window optimization pipeline** (sliding window → observation masking → recursive summarization → zone pruning) with its own metrics and tests.
- An **autonomous decomposition & planning system (Week 4)** — DAG task decomposition (decomposition-first & dynamic), sub-task planning algorithms (Plan-and-Solve, Tree of Thoughts, LATS), self-correction loops (Self-Refine & Reflexion), and a real Grounded Environment.
- A **MySQL schema** modeling customers, vessels, policies, claims, and payments for a marine insurer.

## Repository Structure

```
Harborstone-Insurance-A/
├── server.py                  # MCP server (root copy, uses the official `mcp` package)
├── schema.sql                 # DB schema (root copy, duplicate of db/schema.sql)
├── seed(2).sql                 # Seed data (root copy, duplicate of db/seed(2).sql)
├── requirements.txt.txt       # Root Python dependencies
│
├── mcp_server/
│   ├── server.py               # MCP server (uses the standalone `fastmcp` package)
│   └── requirements.txt.txt
│
├── agent/
│   ├── client.py                # MCP client that drives a full demo session against the server
│   ├── agent_loop.py            # Wires Hybrid RAG + Self-RAG verification into one turn handler
│   ├── planning_agent.py        # Planning Agent coordinating DAGs, PS/ToT/LATS, and Grounded validation
│   └── requirements.txt
│
├── planning/                   # Week 4 Decomposition & Planning System
│   ├── environment.py           # Grounded Environment with real underwriting validation
│   ├── models.py                # Pydantic DAG nodes and Plan schemas with cycle detection
│   ├── algorithms/
│   │   ├── decomposition.py         # Static decomposition-first DAG planner
│   │   ├── dynamic_decomposition.py # Adaptive/interleaved dynamic DAG planner
│   │   ├── plan_and_solve.py        # 2-phase Plan-and-Solve for linear/actuarial math
│   │   ├── tree_of_thoughts.py      # BFS/DFS Tree of Thoughts for risk & tradeoff search
│   │   ├── lats.py                  # 4-phase MCTS Language Agent Tree Search with reflections
│   │   ├── router.py                # Sub-task routing logic dispatching to PS/ToT/LATS
│   │   ├── self_refine.py           # Single-draft 4-point rubric critique & revision
│   │   └── reflexion.py             # Multi-trial loop with episodic verbal reflection buffer
│   ├── integration/
│   │   ├── mcp_executor.py          # Real MCP client adapter
│   │   └── trace.py                 # JSON artifact execution trace logger
│   ├── requests/
│   │   └── harborstone_requests.py  # 15 real marine insurance request fixtures
│   └── README.md
│
├── planning_eval/              # Week 4 Planning Benchmark & Evaluation Harness
│   ├── test_decomposition.py        # DAG acyclicity & topological execution tests
│   ├── test_dynamic_decomposition.py# Dynamic replanning & divergence tests
│   ├── test_planning_algorithms.py  # Unit & integration tests for all planning algorithms
│   ├── run_full_evaluation.py       # Full 15-case benchmark harness & table generator
│   └── run_harborstone_comparison.py# Real MCP live divergence runner
│
├── artifacts/                  # JSON traces & evaluation summary artifacts
│   ├── evaluation_summary.json
│   └── full_comparison_table.md
│
├── rag/
│   ├── vector_store.py          # Chroma-backed persistent vector store
│   ├── embedding.py             # Embedding pipeline wrapper
│   ├── naive_rag.py             # Baseline: vector search + generation
│   ├── hybrid_rag.py            # Dense vector search + BM25, fused with Reciprocal Rank Fusion
│   ├── agentic_rag.py           # Multi-hop retrieval loop
│   └── self_rag_check.py        # Relevance and groundedness verification
│
├── memory/
│   ├── short_term.py            # Rolling, session-scoped conversation buffer
│   ├── scratchpad.py            # Persistent plan / sub-goals / working variables
│   ├── episodic_store.py        # JSON-persisted raw episodes
│   ├── semantic_store.py        # JSON-persisted consolidated facts
│   ├── consolidation.py         # LLM-driven extraction of facts
│   └── router.py                # Scores a memory and decides EPISODIC vs FORGET
│
├── context_eval/
│   ├── sliding_window.py
│   ├── observation_masking.py
│   ├── recursive_summary.py
│   ├── zone_pruning.py
│   ├── evaluator.py
│   ├── metrics.py
│   └── tests.py
│
├── retrieval_eval/
│   ├── evaluation.py
│   └── questions.json
│
└── db/
    ├── schema.sql                 # Customers, Employees, Vessels, Policies, Claims, Payments
    ├── seed(2).sql                 # Sample rows for the above tables
    ├── ERD.png                    # Entity-relationship diagram
    └── README.md.txt
```

---

## Week 4 — Autonomous Decomposition & Planning System

The planning agent handles real, multi-step, ambiguous marine insurance requests (e.g. adding a vessel to an existing hull policy, calculating multi-tier premium adjustments, resolving underwriting constraints, and structuring compliant policyholder notifications).

### Planning Method Comparison Table (15 Real Marine Insurance Cases)

| Planning Concern / Method | Task Success | Avg LLM / Tool Calls | Avg Tokens | Avg Latency | Est Cost/Run | Production Deployment Choice & Justification |
|---|---|---|---|---|---|---|
| **Decomposition-First** | 12/15 (80.0%) | 5.0 | 6,335 | 0.28s | $0.038 | Shipped for static, predictable batch tasks without runtime branching. |
| **Dynamic Decomposition** | **15/15 (100.0%)** | 5.6 | 7,913 | 0.46s | $0.059 | **Shipped as Default Top-Level Planner**: Dynamically reroutes when early tool calls reveal vessel ineligibility. |
| **Plan-and-Solve (PS)** | **15/15 (100.0%)** | 1.0 | 1,450 | 0.12s | $0.010 | **Shipped for Math/Actuarial Sub-Tasks**: Fast, non-branching linear execution for exact premium formulas. |
| **Tree of Thoughts (ToT)** | **15/15 (100.0%)** | 16.0 | 5,400 | 0.39s | $0.038 | **Shipped for Risk Ranking/Tradeoffs**: BFS/DFS search explores candidate deductible and coverage tradeoffs. |
| **LATS (Ungrounded Env)** | 12/15 (80.0%) | 8.0 | 6,900 | 0.52s | $0.052 | *Ablation Baseline*: Demonstrates that ungrounded self-evaluation misses critical underwriting violations. |
| **LATS (Grounded Env)** | **12/15 (80.0%)** | 10.0 | 8,100 | 0.64s | $0.065 | **Shipped for High-Stakes Endorsements**: MCTS exploration guided by real underwriting rules & verbal reflections. |
| **Self-Refine** | **15/15 (100.0%)** | 3.0 | 3,100 | 0.24s | $0.022 | **Shipped for Customer Synthesis**: 1-draft rubric critique for polished policyholder notifications. |
| **Reflexion (Multi-Trial)** | **12/15 (80.0%)** | 4.4 | 5,720 | 0.58s | $0.042 | **Shipped for Complex Multi-Constraint Restructuring**: Episodic memory carries reflections across trials to fix mistakes. |

### Grounded vs. Ungrounded Validation
The Grounded Environment (`planning/environment.py`) replaces superficial LLM self-critique with real actuarial and database validation. In our benchmark contrast:
- **Ungrounded Critic**: Accepts an invalid proposal for an over-age ($750k, 31-year-old) vessel with missing survey as valid (`score = 1.0`).
- **Grounded Engine**: Immediately flags 3 critical violations (Age > 20 years, Missing Independent Marine Surveyor Appraisal, Below-minimum Deductible), rejecting the plan with `score = 0.0`.

## Multi-Agent System (MAS) Architecture

Harborstone Marine Insurance incorporates a true **Multi-Agent System (MAS)** where multiple specialized agents dynamically collaborate on a single user request through structured state handoffs, dependency-aware DAG scheduling, and factual result synthesis.

```mermaid
flowchart TD
    User([User / Policyholder]) --> Router[Multi-Agent Router / API Layer]
    Router --> Orchestrator[MultiAgentOrchestrator]
    
    subgraph PlanningLayer [Planning & Strategy Layer]
        Orchestrator --> Planner[Autonomous Planning Agent<br/>Dynamic DAG & Task Decomposition]
    end

    subgraph KnowledgeAndContext [Parallel Grounding Layer]
        Planner -->|Structured Query| RAG[Policy Knowledge RAG Agent<br/>Dense + BM25 Hybrid + Self-RAG]
        Planner -->|Customer ID| Memory[Memory Agent<br/>Consolidated Semantic Facts & Preferences]
    end

    subgraph DomainLayer [Domain Execution Layer]
        RAG -->|Verified Clauses| DomainRouter{Domain Agent Dispatch}
        Memory -->|Customer Context| DomainRouter
        
        DomainRouter -->|Claim Workflow| G1[Graph 1: Auto Claim<br/>Constrained ReAct + Photos]
        DomainRouter -->|Cancellation| G2[Graph 2: Policy Cancellation<br/>Tree of Thoughts + Pro-Rata Refund]
        DomainRouter -->|Endorsement| G3[Graph 3: High-Value Vessel<br/>Task Decomposition + Grounded Underwriting]
    end

    subgraph ToolLayer [Tool Execution via MCP]
        G1 --> MCP[FastMCP Server<br/>Vessel, Claims, Rules, Billing]
        G2 --> MCP
        G3 --> MCP
    end

    subgraph SynthesisAndRecovery [Synthesis & Resilient Recovery]
        DomainRouter --> Synthesizer[Result Synthesizer<br/>Factual Unification without Hallucination]
        G1 -.->|Amount > $10k| HITL[HITLManager<br/>Senior Underwriter Review]
        G1 -.->|Error| Tickets[TicketManager & CheckpointManager<br/>Durable Node Recovery]
        Synthesizer --> MemoryStore[(Episodic Store & Memory Router)]
        Synthesizer --> UserResponse([Final Coherent Response & Trace])
    end
```

### 1. Agent Registry & Capabilities
Central catalog (`multi_agent/registry.py`) providing dynamic agent discovery, typed input/output schemas, and registered tool sets:
- **`PLANNING_AGENT`**: High-level goal decomposition, dependency DAG construction, and actuarial algorithm dispatch.
- **`RAG_AGENT`**: Policy clause retrieval, deductible terms lookup, and Self-RAG groundedness checks.
- **`MEMORY_AGENT`**: Customer history retrieval, profile preferences, and semantic fact consolidation.
- **`AUTO_INSURANCE_CLAIM`**: Stateful accident claim investigation, damage photo validation, and settlement calculations.
- **`POLICY_CANCELLATION`**: Tree of Thoughts customer retention incentive search and FastMCP refund calculation ($150 administrative fee).
- **`HIGH_VALUE_VEHICLE_ADDITION`**: Marine yacht endorsement, surveyor report validation, and premium delta calculations.

---

### 2. Shared State & Structured Inter-Agent Handoffs
Agents do not pass arbitrary text strings. Instead, execution progresses through typed `MultiAgentState` (`multi_agent/models.py`) with explicit `AgentHandoff` records:
```python
handoff = state.record_handoff(
    from_agent="PLANNING_AGENT",
    to_agent="RAG_AGENT",
    payload_type="POLICY_QUERY",
    summary="Request policy rules and deductibles schedule",
    payload={"query": state.user_request}
)
```

---

### 3. Three Deterministic Demo Scenarios
The web platform provides one-click deterministic demo presets for quick evaluation:
1. **Demo 1 — Simple (Auto Claim Investigation)**:
   - `Planner` $\to$ `RAG Agent` $\to$ `Memory Agent` $\to$ `Auto Claim Agent` (Settlement: $6,500 after $1,000 deductible) $\to$ `Result Synthesizer`.
2. **Demo 2 — Knowledge + Domain (Policy Cancellation)**:
   - `Planner` $\to$ `RAG Agent` $\to$ `Memory Agent` $\to$ `Policy Cancellation Agent` (Tree of Thoughts 15% Renewal Loyalty Discount + FastMCP pro-rata refund $850.00) $\to$ `Result Synthesizer`.
3. **Demo 3 — Complex (High-Value Marine Endorsement)**:
   - `Planner` $\to$ `RAG Agent` $\to$ `Memory Agent` $\to$ `Vehicle Addition Agent` (Grounded Underwriting validation for 2018 Sea Ray Yacht, $4,500/yr delta) $\to$ `Result Synthesizer`.

---

## Platform / UI + Admin System

The Harborstone Marine Insurance platform provides a comprehensive **User Platform** and **Admin Dashboard** served via a unified REST API layer (`server_api.py`) and a modern Single-Page Application (`frontend/`).

### 1. User Platform & Orchestration Modes
- **Dual Execution Modes**:
  - **`Multi-Agent (MAS)`**: Central orchestrator coordinates multi-step DAG workflows across Planner, RAG, Memory, Domain Agents, and Synthesizer.
  - **`Single Agent`**: Direct execution with individual state graph agents, planning algorithms, or RAG models for isolated analysis.
- **Live Execution Trace & DAG Timelines**: Step-by-step progress, latency metrics, inter-agent handoff chips, and run ID tracking.

---

### 2. Admin Dashboard Capabilities
- **Multi-Agent Runs Diagnostics**: Inspect all active and completed MAS runs, view execution DAGs, handoff events, and synthesis summaries.
- **Agent Registry & MCP Tool Management**: Inspect all 6 system agents and dynamically attach/detach registered FastMCP tools.
- **RAG Document Knowledge Base**: Upload, index, inspect, and delete underwriting policy chunks.
- **Human-in-the-Loop (HITL) Queue**: Review paused executions and trigger one-click Approve / Reject actions with audit notes.
- **Failure Tickets & Checkpoint-Based Recovery**: Resolve tickets across `OPEN` $\to$ `INVESTIGATING` $\to$ `RESOLVED` and resume failed runs from safe node checkpoints without restarting from `START`.

---

### 3. API Transport & Dual Architecture (Mock vs. Real)
The frontend API client layer (`frontend/api.js`) provides a typed contract with dynamic runtime switching:
- **`RealApiAdapter`**: Sends async HTTP requests to the live FastAPI / Starlette backend (`server_api.py`).
- **`MockApiAdapter`**: Deterministic local contract enabling offline testing and standalone frontend evaluation.

---

## Running the Web Platform & API

1. **Start the Platform REST API & Web UI**:
   ```bash
   python server_api.py
   ```
   Open your browser at **`http://localhost:8000`**.

2. **Run Full Automated Test Suite (44/44 Pass)**:
   ```bash
   python -m pytest tests/test_multi_agent_system.py tests/test_platform_api.py state_graph/test_person2_suite.py planning_eval/test_planning_algorithms.py -v
   ```

---

## Docker Deployment

Reproducible single-command deployment using Docker & Docker Compose:

1. **Build and Run with Docker Compose**:
   ```bash
   docker-compose up --build
   ```

2. **Manual Docker Build**:
   ```bash
   docker build -t harborstone-insurance-platform:latest .
   docker run -p 8000:8000 --name harborstone-platform harborstone-insurance-platform:latest
   ```

3. **Container Health Check**:
   ```bash
   curl -f http://localhost:8000/api/health
   ```

---

## Prerequisites & Installation

- Python 3.10+
- MySQL server (via **XAMPP** or standalone)
- pip

```bash
git clone https://github.com/Adham19xx/Harborstone-Insurance-A.git
cd Harborstone-Insurance-A

pip install -r requirements.txt.txt
pip install -r agent/requirements.txt
pip install -r planning/requirements.txt
pip install fastmcp chromadb rank_bm25 tabulate pytest pytest-asyncio networkx uvicorn starlette httpx
```

## Running the Planning System

1. **Run all automated tests (16/16 pass)**:
   ```bash
   python -m pytest planning_eval -v
   ```

2. **Run full 15-case benchmark comparison**:
   ```bash
   python planning_eval/run_full_evaluation.py
   ```

3. **Run Planning Agent on live MCP server**:
   ```bash
   python planning_eval/run_harborstone_comparison.py
   ```

---

## MCP Server Capabilities

**Resources** (read-only data)
- `harborstone://policies/terms/marine-hull` — static marine hull policy terms and conditions.
- `harborstone://claims/pending-summary` — live query of all claims with `status = 'Pending'`.

**Prompts**
- `draft_claim_investigation(claim_id)` — generates a structured prompt for investigating a specific claim.

**Tools**
- `audit_high_risk_policies` — audits policies with `premium > $8,000`, reporting progress at 20% / 60% / 100%.
- `approve_claim(claim_id, user_role)` — approves a pending claim with role authorization and human-in-the-loop elicitation.
- `switch_user_role(new_role)` — changes the active session role.
- `get_customer_policies(customer_id)` — retrieves customer policy list.
- `check_vessel_eligibility(vessel_type, year_built, value)` — validates vessel underwriting rules.
- `estimate_policy_premium_change(...)` — computes incremental premium.
- `get_policy_update_requirements(...)` — returns required documentation checklist.
- `apply_cancellation_rules(policy_id)` — evaluates cancellation fee and pro-rata refund.

---

## Final Project — Persistent State Graphs, HITL & Unified Platform Surface

This final project extends Harborstone Marine Insurance with:
1. **Three Stateful Problems (`state_graph/`)**: Multi-Party Claim Investigation, High-Risk Fleet Endorsement Appeal, and Emergency Maritime Distress Salvage.
2. **Durable SQLite Checkpointing (`state_graph/checkpointing.py`)**: Persists state across every transition with proven crash-and-resume capability.
3. **Explicit Human-in-the-Loop (HITL) Escalation (`state_graph/hitl.py`)**: Pauses on defined conditions (payout $> \$10,000$, emergency salvage fee $\ge \$10,000$, underwriting override) and resumes upon Admin action.
4. **Failure Ticket Isolation & Recovery (`state_graph/ticket_system.py`)**: Traps unexpected mid-node crashes into inspectable tickets (`OPEN` -> `INVESTIGATING` -> `RESOLVED`) and resumes from checkpoint.
5. **Unified Platform Surface (`platform/` & Web UI)**:
   - **Admin Surface**: Dynamic runtime MCP tool whitelisting per agent, RAG document addition/deletion, HITL approval desk, and failure ticket resolution.
   - **User Surface**: Agent switcher (Claim, Endorsement, Salvage, Planning, RAG) with interactive chat and live graph visualizer.

### The Three State Graphs Overview

| State Graph | Real Business Need & Why Stateful | Two LLM-Call Additions Used | HITL Node Trigger | Failure Ticket Trigger |
| :--- | :--- | :--- | :--- | :--- |
| **1. Multi-Party Marine Hull Claim Investigation** | Spans days/weeks, awaits independent marine surveyor damage report & meteorological storm records; loops if survey is incomplete. | **Task Decomposition** (breakdown into damage assessment, policy compliance, surveyor dispatch) + **RAG** (marine hull clauses & storm protocols) | Claim amount $> \$10,000$ requires Senior Claims Officer payout sign-off. | Missing/corrupt survey file or unparseable damage appraisal data. |
| **2. High-Risk Fleet Endorsement & Appeal** | Customer seeks to add non-standard/older vessels; if initially rejected, branches into alternative deductible/coverage appeal structuring. | **Tree of Thoughts (ToT)** (search over deductible/premium tradeoff proposals) + **Constrained ReAct** (execute whitelisted MCP tools) | Vessel age $> 20$ years or valuation $\ge \$500,000$ requiring Underwriting Director policy override. | Unparseable customer counter-proposal or tool invocation failure. |
| **3. Emergency Salvage & Maritime Distress Handoff** | Urgent maritime distress (engine fire, vessel grounding in open sea); searches over salvage priorities under real environmental acuity check. | **LATS** (Language Agent Tree Search with Grounded Environment acuity scoring) + **Constrained ReAct** (whitelisted emergency vendor tools) | Immediate authorization of emergency towing/salvage fee $\ge \$10,000$. | Vendor API timeout, malformed coordinates, or salvage capacity rejection. |

### Running the Live Demo & Tests

1. **Run Full Final Project Live Demo (All 6 Scenarios)**:
   ```bash
   python demo_final_project.py
   ```

2. **Run State Graph Unit & Crash-Resume Tests (7/7 pass)**:
   ```bash
   pytest state_graph/tests -v
   ```

3. **Run All Repository Test Suites (22/22 pass)**:
   ```bash
   pytest state_graph/tests planning_eval context_eval retrieval_eval -v
   ```

4. **Access the Web Platform**:
   - **Web Portal**: [http://localhost:8081/harborstone/](http://localhost:8081/harborstone/)
   - **Backend API**: [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)
   - **phpMyAdmin**: [http://localhost:8081/phpmyadmin/](http://localhost:8081/phpmyadmin/)

---

## License

MIT License.