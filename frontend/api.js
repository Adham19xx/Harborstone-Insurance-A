/**
 * Harborstone Insurance Platform API Client Layer
 * Provides typed contracts and seamless switching between Real Backend API and Mock API.
 */

// Global API Mode Configuration: "real" or "mock"
let CURRENT_API_MODE = localStorage.getItem("harborstone_api_mode") || "real";

export function getApiMode() {
    return CURRENT_API_MODE;
}

export function setApiMode(mode) {
    CURRENT_API_MODE = mode;
    localStorage.setItem("harborstone_api_mode", mode);
    console.log(`[Harborstone API] Switched mode to: ${mode.toUpperCase()}`);
}

const BASE_URL = window.location.origin;

/**
 * Real API Adapter — Communicates directly with the Python REST API server.
 */
const RealApiAdapter = {
    async getHealth() {
        const res = await fetch(`${BASE_URL}/api/health`);
        if (!res.ok) throw new Error(`Health check failed: ${res.statusText}`);
        return await res.json();
    },

    async getStats() {
        const res = await fetch(`${BASE_URL}/api/stats`);
        if (!res.ok) throw new Error(`Failed to fetch stats: ${res.statusText}`);
        return await res.json();
    },

    async getAgents() {
        const res = await fetch(`${BASE_URL}/api/agents`);
        if (!res.ok) throw new Error(`Failed to fetch agents: ${res.statusText}`);
        return await res.json();
    },

    async getMcpTools() {
        const res = await fetch(`${BASE_URL}/api/mcp/tools`);
        if (!res.ok) throw new Error(`Failed to fetch MCP tools: ${res.statusText}`);
        return await res.json();
    },

    async getAgentTools(agentId) {
        const res = await fetch(`${BASE_URL}/api/agents/${encodeURIComponent(agentId)}/tools`);
        if (!res.ok) throw new Error(`Failed to fetch tools for ${agentId}: ${res.statusText}`);
        return await res.json();
    },

    async attachAgentTool(agentId, toolName) {
        const res = await fetch(`${BASE_URL}/api/agents/${encodeURIComponent(agentId)}/tools`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ tool_name: toolName })
        });
        if (!res.ok) throw new Error(`Failed to attach tool ${toolName}: ${res.statusText}`);
        return await res.json();
    },

    async detachAgentTool(agentId, toolName) {
        const res = await fetch(`${BASE_URL}/api/agents/${encodeURIComponent(agentId)}/tools/${encodeURIComponent(toolName)}`, {
            method: "DELETE"
        });
        if (!res.ok) throw new Error(`Failed to detach tool ${toolName}: ${res.statusText}`);
        return await res.json();
    },

    async sendChat(payload) {
        const res = await fetch(`${BASE_URL}/api/chat`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });
        if (!res.ok) {
            const err = await res.json().catch(() => ({}));
            throw new Error(err.error || `Chat execution failed: ${res.statusText}`);
        }
        return await res.json();
    },

    async getRagDocs() {
        const res = await fetch(`${BASE_URL}/api/rag/documents`);
        if (!res.ok) throw new Error(`Failed to fetch RAG docs: ${res.statusText}`);
        return await res.json();
    },

    async addRagDoc(doc) {
        const res = await fetch(`${BASE_URL}/api/rag/documents`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(doc)
        });
        if (!res.ok) throw new Error(`Failed to add RAG doc: ${res.statusText}`);
        return await res.json();
    },

    async deleteRagDoc(docId) {
        const res = await fetch(`${BASE_URL}/api/rag/documents/${encodeURIComponent(docId)}`, {
            method: "DELETE"
        });
        if (!res.ok) throw new Error(`Failed to delete RAG doc ${docId}: ${res.statusText}`);
        return await res.json();
    },

    async getHitlRequests() {
        const res = await fetch(`${BASE_URL}/api/hitl/requests`);
        if (!res.ok) throw new Error(`Failed to fetch HITL requests: ${res.statusText}`);
        return await res.json();
    },

    async resolveHitlRequest(requestId, decision, notes, decidedBy = "admin@harborstone.com") {
        const res = await fetch(`${BASE_URL}/api/hitl/requests/${encodeURIComponent(requestId)}/decision`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ decision, decided_by: decidedBy, decision_notes: notes })
        });
        if (!res.ok) throw new Error(`Failed to resolve HITL request: ${res.statusText}`);
        return await res.json();
    },

    async getTickets() {
        const res = await fetch(`${BASE_URL}/api/tickets`);
        if (!res.ok) throw new Error(`Failed to fetch tickets: ${res.statusText}`);
        return await res.json();
    },

    async getTicket(ticketId) {
        const res = await fetch(`${BASE_URL}/api/tickets/${encodeURIComponent(ticketId)}`);
        if (!res.ok) throw new Error(`Failed to fetch ticket ${ticketId}: ${res.statusText}`);
        return await res.json();
    },

    async resolveTicket(ticketId, note) {
        const res = await fetch(`${BASE_URL}/api/tickets/${encodeURIComponent(ticketId)}/resolve`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ resolution_note: note })
        });
        if (!res.ok) throw new Error(`Failed to resolve ticket ${ticketId}: ${res.statusText}`);
        return await res.json();
    },

    async resumeRun(runId, note) {
        const res = await fetch(`${BASE_URL}/api/runs/${encodeURIComponent(runId)}/resume`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ resolution_note: note })
        });
        if (!res.ok) throw new Error(`Failed to resume run ${runId}: ${res.statusText}`);
        return await res.json();
    },

    async getMasRuns() {
        const res = await fetch(`${BASE_URL}/api/mas/runs`);
        if (!res.ok) throw new Error(`Failed to fetch Multi-Agent runs: ${res.statusText}`);
        return await res.json();
    },

    async getMasRun(runId) {
        const res = await fetch(`${BASE_URL}/api/mas/runs/${encodeURIComponent(runId)}`);
        if (!res.ok) throw new Error(`Failed to fetch Multi-Agent run ${runId}: ${res.statusText}`);
        return await res.json();
    },

    async resumeMasRun(runId, note) {
        const res = await fetch(`${BASE_URL}/api/mas/runs/${encodeURIComponent(runId)}/resume`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ resolution_note: note })
        });
        if (!res.ok) throw new Error(`Failed to resume Multi-Agent run ${runId}: ${res.statusText}`);
        return await res.json();
    }
};

/**
 * Mock API Adapter — Self-contained deterministic mock implementation.
 * Used for offline execution, fallback, and isolated UI testing.
 */
let mockDb = {
    agents: [
        {
            id: "AUTO_INSURANCE_CLAIM",
            name: "Auto Claim Investigation Agent",
            category: "State Graph",
            description: "Handles auto/marine claim verification with Constrained ReAct evidence validation and Policy RAG retrieval.",
            status: "ACTIVE",
            attached_tools: ["audit_high_risk_policies", "approve_claim", "get_customer_policies"],
            techniques: ["Constrained ReAct", "Policy RAG Retriever", "Checkpointing", "HITL Pause"],
            capabilities: ["Claim validation", "Evidence checklist", "Deductible lookup", "HITL routing"]
        },
        {
            id: "POLICY_CANCELLATION",
            name: "Policy Cancellation & Retention Agent",
            category: "State Graph",
            description: "Evaluates policy cancellation requests, applies pro-rata refund terms via MCP, and runs Tree of Thoughts (ToT) search for retention incentives.",
            status: "ACTIVE",
            attached_tools: ["apply_cancellation_rules", "get_customer_policies"],
            techniques: ["Tree of Thoughts (ToT)", "Policy RAG", "Pro-rata Refund MCP", "Retention Evaluation"],
            capabilities: ["Cancellation terms", "Refund calculation", "Retention offers", "Policy termination"]
        },
        {
            id: "HIGH_VALUE_VEHICLE_ADDITION",
            name: "High-Value Vehicle Addition Agent",
            category: "State Graph",
            description: "Coordinates high-value yacht/vessel policy endorsements using Task Decomposition and Constrained ReAct document checking.",
            status: "ACTIVE",
            attached_tools: ["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements"],
            techniques: ["Task Decomposition", "Constrained ReAct", "Vessel Verification MCP", "Premium Estimation"],
            capabilities: ["Vessel underwriting", "Document verification", "Premium recalculation", "Endorsement issuance"]
        },
        {
            id: "PLANNING_AGENT",
            name: "Autonomous Marine Planning Agent",
            category: "Decomposition & Planning",
            description: "Solves complex multi-step insurance goals using Dynamic/Static DAGs, PS, ToT, Grounded LATS, Self-Refine, and Reflexion.",
            status: "ACTIVE",
            attached_tools: ["get_vessel", "check_vessel_eligibility", "estimate_policy_premium_change", "get_policy_update_requirements", "apply_cancellation_rules"],
            techniques: ["Dynamic DAG Decomposition", "Plan-and-Solve (PS)", "Tree of Thoughts (ToT)", "Grounded LATS", "Self-Refine", "Reflexion"],
            capabilities: ["Multi-task DAG planning", "Actuarial calculations", "Tradeoff search", "Grounded underwriting validation"]
        },
        {
            id: "RAG_AGENT",
            name: "Harborstone Knowledge & Policy RAG",
            category: "Retrieval & Verification",
            description: "Multi-mode RAG engine supporting Naive, Hybrid Dense+BM25, Agentic Multi-Hop, and Self-RAG verification checks.",
            status: "ACTIVE",
            attached_tools: [],
            techniques: ["Chroma Vector DB", "BM25 Keyword Search", "Reciprocal Rank Fusion", "Self-RAG Groundedness Check"],
            capabilities: ["Underwriting policy retrieval", "Claim clause lookup", "Grounded hallucination check"]
        },
        {
            id: "MEMORY_AGENT",
            name: "Multi-Layer Agent Memory System",
            category: "Memory & Consolidation",
            description: "Manages Short-Term Conversation buffer, Scratchpad working goals, Episodic history, and Semantic fact consolidation.",
            status: "ACTIVE",
            attached_tools: [],
            techniques: ["Short-term Buffer", "Scratchpad Store", "Episodic Router", "LLM Fact Consolidation"],
            capabilities: ["Customer preference tracking", "Fact contradiction resolution", "Session context persistence"]
        }
    ],
    mcpTools: [
        { name: "audit_high_risk_policies", description: "Audits policies with premium > $8,000, reporting progress at 20% / 60% / 100%.", category: "Risk & Underwriting" },
        { name: "approve_claim", description: "Approves a pending claim with role authorization and human-in-the-loop elicitation.", category: "Claims" },
        { name: "switch_user_role", description: "Changes the active session role and broadcasts tool updates.", category: "Session & Security" },
        { name: "get_customer_policies", description: "Retrieves active/recent marine policies for a specific customer from database.", category: "Policy Data" },
        { name: "get_vessel", description: "Retrieves detailed vessel specification, hull value, and year built.", category: "Vessel Data" },
        { name: "check_vessel_eligibility", description: "Validates marine vessel underwriting rules (age <= 20, type in {Boat, Yacht}, value > 0).", category: "Underwriting" },
        { name: "estimate_policy_premium_change", description: "Computes incremental annual policy premium using marine actuarial rates.", category: "Actuarial" },
        { name: "get_policy_update_requirements", description: "Returns documentation checklist required for adding or updating a vessel policy.", category: "Compliance" },
        { name: "apply_cancellation_rules", description: "Evaluates policy cancellation fee ($150) and pro-rata refund calculations.", category: "Billing & Lifecycle" }
    ],
    ragDocs: [
        { id: "mock-doc-1", title: "Marine Hull Terms & Conditions", content: "Claims above $10,000 USD require Senior Claims Officer approval. Storm damage claims must include official meteorological verification.", category: "Hull Policy", type: "Terms", created_at: "2026-08-20T10:00:00Z" },
        { id: "mock-doc-2", title: "Deductibles & Actuarial Limits", content: "Standard marine deductible is 2.5% of declared hull value, minimum $2,500. Vessels over $500k require $10,000 deductible.", category: "Underwriting", type: "Deductible", created_at: "2026-08-21T12:00:00Z" },
        { id: "mock-doc-3", title: "Policy Cancellation Rules", content: "Administrative fee of $150 applies to standard cancellations. Pro-rata refund calculated based on remaining unexpired days.", category: "Lifecycle", type: "Cancellation", created_at: "2026-08-22T14:30:00Z" }
    ],
    hitlRequests: [
        {
            request_id: "mock-hitl-001",
            run_id: "run-mock-claim-99",
            graph_name: "AUTO_INSURANCE_CLAIM",
            current_state: "PAUSED_FOR_HITL",
            reason: "Claim #301 amount ($14,500.00) exceeds automatic threshold ($10,000.00)",
            prompt: "Please approve or reject claim #301 settlement of $14,500.00.",
            status: "PENDING",
            allowed_actions: ["APPROVE", "REJECT"],
            decision: null,
            decided_by: null,
            decision_notes: null,
            created_at: "2026-08-23T22:00:00Z"
        }
    ],
    tickets: [
        {
            ticket_id: "mock-ticket-01",
            run_id: "run-mock-mcp-fail",
            graph_name: "AUTO_INSURANCE_CLAIM",
            failed_node: "VALIDATE_EVIDENCE",
            failure_type: "MCP_FAILURE",
            error_message: "Simulated stdio MCP timeout on tool 'get_customer_policies'",
            checkpoint_version: 2,
            status: "OPEN",
            recovery_attempts: 0,
            resolution_note: null,
            created_at: "2026-08-23T21:45:00Z"
        },
        {
            ticket_id: "mock-ticket-02",
            run_id: "run-mock-val-fail",
            graph_name: "HIGH_VALUE_VEHICLE_ADDITION",
            failed_node: "VERIFY_VESSEL_ELIGIBILITY",
            failure_type: "VALIDATION_FAILURE",
            error_message: "Vessel condition survey report missing certified surveyor signature",
            checkpoint_version: 3,
            status: "INVESTIGATING",
            recovery_attempts: 1,
            resolution_note: null,
            created_at: "2026-08-23T22:10:00Z"
        }
    ]
};

const MockApiAdapter = {
    async getHealth() {
        await new Promise(r => setTimeout(r, 80));
        return { status: "healthy", service: "Harborstone Mock API", version: "1.0.0-mock", timestamp: new Date().toISOString() };
    },

    async getStats() {
        await new Promise(r => setTimeout(r, 80));
        const open = mockDb.tickets.filter(t => t.status === "OPEN").length;
        const inv = mockDb.tickets.filter(t => t.status === "INVESTIGATING").length;
        const res = mockDb.tickets.filter(t => t.status === "RESOLVED").length;
        const pendingHitl = mockDb.hitlRequests.filter(h => h.status === "PENDING").length;

        return {
            active_runs: 3,
            total_tickets: mockDb.tickets.length,
            open_tickets: open,
            investigating_tickets: inv,
            resolved_tickets: res,
            pending_hitl_requests: pendingHitl,
            rag_document_chunks: mockDb.ragDocs.length,
            available_mcp_tools: mockDb.mcpTools.length,
            registered_agents: mockDb.agents.length
        };
    },

    async getAgents() {
        await new Promise(r => setTimeout(r, 100));
        return JSON.parse(JSON.stringify(mockDb.agents));
    },

    async getMcpTools() {
        await new Promise(r => setTimeout(r, 100));
        return JSON.parse(JSON.stringify(mockDb.mcpTools));
    },

    async getAgentTools(agentId) {
        await new Promise(r => setTimeout(r, 80));
        const agent = mockDb.agents.find(a => a.id === agentId.toUpperCase());
        const attachedNames = agent ? agent.attached_tools : [];
        const attachedDefs = mockDb.mcpTools.filter(t => attachedNames.includes(t.name));
        return { agent_id: agentId, attached_tools: attachedDefs };
    },

    async attachAgentTool(agentId, toolName) {
        await new Promise(r => setTimeout(r, 100));
        const agent = mockDb.agents.find(a => a.id === agentId.toUpperCase());
        if (agent && !agent.attached_tools.includes(toolName)) {
            agent.attached_tools.push(toolName);
        }
        return { success: true, message: `[Mock] Tool '${toolName}' attached to ${agentId}`, attached_tools: agent ? agent.attached_tools : [] };
    },

    async detachAgentTool(agentId, toolName) {
        await new Promise(r => setTimeout(r, 100));
        const agent = mockDb.agents.find(a => a.id === agentId.toUpperCase());
        if (agent) {
            agent.attached_tools = agent.attached_tools.filter(t => t !== toolName);
        }
        return { success: true, message: `[Mock] Tool '${toolName}' detached from ${agentId}`, attached_tools: agent ? agent.attached_tools : [] };
    },

    async sendChat(payload) {
        await new Promise(r => setTimeout(r, 400));
        const runId = `run-mock-${Math.random().toString(36).substring(2, 7)}`;
        const agentType = payload.agent_type || "state_graph";

        if (agentType === "state_graph") {
            const agent = payload.selected_agent || "AUTO_INSURANCE_CLAIM";
            return {
                run_id: runId,
                agent_type: "state_graph",
                selected_agent: agent,
                status: "COMPLETED",
                current_state: "CLOSE_CLAIM",
                response: `✅ [Mock] Request processed by **${agent}** State Graph.\n- Validated evidence via Constrained ReAct\n- Verified policy terms with Policy RAG\n- Settlement calculated: $6,500.00`,
                history: [
                    { type: "TRANSITION", from_state: "START", to_state: "VALIDATE_CLAIM", message: "Claim validated" },
                    { type: "TRANSITION", from_state: "VALIDATE_CLAIM", to_state: "VALIDATE_EVIDENCE", message: "Evidence checked" },
                    { type: "TRANSITION", from_state: "VALIDATE_EVIDENCE", to_state: "CLOSE_CLAIM", message: "Settlement finalized" }
                ],
                checkpoint_version: 3,
                latency_ms: 380
            };
        } else if (agentType === "planning") {
            return {
                run_id: runId,
                agent_type: "planning",
                planning_method: payload.planning_method || "dynamic",
                status: "COMPLETED",
                response: `🎯 [Mock] **Planning Agent** solved request with **${payload.planning_method || "dynamic"}** DAG:\n1. Fetch customer policies (MCP)\n2. Grounded Underwriting check: APPROVED\n3. Premium change estimated: +$4,500/yr\n4. Verified acyclic execution.`,
                plan_steps: [
                    { step_id: "T1", task: "Query customer policies", algorithm: "MCP", status: "COMPLETED" },
                    { step_id: "T2", task: "Grounded vessel underwriting", algorithm: "Grounded Env", status: "COMPLETED" },
                    { step_id: "T3", task: "Actuarial premium calculation", algorithm: "Plan-and-Solve", status: "COMPLETED" }
                ],
                latency_ms: 450
            };
        } else if (agentType === "rag") {
            return {
                run_id: runId,
                agent_type: "rag",
                status: "COMPLETED",
                response: `📖 [Mock RAG Response]: Retrieved 2 policy clauses.\n> Claims exceeding $10,000 USD require Senior Claims Officer approval. Deductible is 2.5% of declared hull value.`,
                retrieved_chunks: mockDb.ragDocs.slice(0, 2),
                latency_ms: 220
            };
        } else {
            return {
                run_id: runId,
                agent_type: "memory",
                status: "COMPLETED",
                decision: "EPISODIC",
                response: `🧠 [Mock Memory]: Memory router evaluated message and stored in episodic buffer.`,
                latency_ms: 180
            };
        }
    },

    async getRagDocs() {
        await new Promise(r => setTimeout(r, 80));
        return JSON.parse(JSON.stringify(mockDb.ragDocs));
    },

    async addRagDoc(doc) {
        await new Promise(r => setTimeout(r, 120));
        const newDoc = {
            id: `mock-doc-${Date.now()}`,
            title: doc.title || "Custom Doc",
            content: doc.content,
            category: doc.category || "General",
            type: "UserUploaded",
            created_at: new Date().toISOString()
        };
        mockDb.ragDocs.unshift(newDoc);
        return { success: true, id: newDoc.id, message: "[Mock] Document indexed into RAG store" };
    },

    async deleteRagDoc(docId) {
        await new Promise(r => setTimeout(r, 80));
        mockDb.ragDocs = mockDb.ragDocs.filter(d => d.id !== docId);
        return { success: true, message: `[Mock] Document ${docId} deleted` };
    },

    async getHitlRequests() {
        await new Promise(r => setTimeout(r, 80));
        return JSON.parse(JSON.stringify(mockDb.hitlRequests));
    },

    async resolveHitlRequest(requestId, decision, notes, decidedBy = "admin@harborstone.com") {
        await new Promise(r => setTimeout(r, 120));
        const req = mockDb.hitlRequests.find(h => h.request_id === requestId);
        if (req) {
            req.status = "RESOLVED";
            req.decision = decision;
            req.decided_by = decidedBy;
            req.decision_notes = notes;
        }
        return { success: true, request_id: requestId, decision, status: "RESOLVED", message: `[Mock] HITL request ${decision}ED` };
    },

    async getTickets() {
        await new Promise(r => setTimeout(r, 80));
        return JSON.parse(JSON.stringify(mockDb.tickets));
    },

    async getTicket(ticketId) {
        await new Promise(r => setTimeout(r, 80));
        const t = mockDb.tickets.find(tk => tk.ticket_id === ticketId);
        return t ? JSON.parse(JSON.stringify(t)) : null;
    },

    async resolveTicket(ticketId, note) {
        await new Promise(r => setTimeout(r, 100));
        const t = mockDb.tickets.find(tk => tk.ticket_id === ticketId);
        if (t) {
            t.status = "RESOLVED";
            t.resolution_note = note;
        }
        return { success: true, ticket: t, message: `[Mock] Ticket ${ticketId} resolved` };
    },

    async resumeRun(runId, note) {
        await new Promise(r => setTimeout(r, 200));
        const t = mockDb.tickets.find(tk => tk.run_id === runId);
        if (t) {
            t.status = "RESOLVED";
            t.resolution_note = note;
        }
        return {
            success: true,
            run_id: runId,
            resumed_from_node: "VALIDATE_EVIDENCE",
            checkpoint_version: 3,
            status: "COMPLETED",
            message: `[Mock] Run '${runId}' successfully resumed from checkpoint without restarting from START.`,
            ticket_status: "RESOLVED"
        };
    },

    async getMasRuns() {
        await new Promise(r => setTimeout(r, 80));
        return [
            {
                run_id: "mas-run-mock-01",
                user_request: "Endorse 2018 Sea Ray Yacht ($450,000) and calculate pro-rata premium",
                mode: "multi",
                status: "COMPLETED",
                completed_agents: ["PLANNING_AGENT", "RAG_AGENT", "MEMORY_AGENT", "HIGH_VALUE_VEHICLE_ADDITION"],
                final_answer: "Multi-Agent coordination completed successfully."
            }
        ];
    },

    async getMasRun(runId) {
        await new Promise(r => setTimeout(r, 80));
        return {
            run_id: runId,
            user_request: "Endorse 2018 Sea Ray Yacht ($450,000)",
            mode: "multi",
            status: "COMPLETED",
            completed_agents: ["PLANNING_AGENT", "RAG_AGENT", "MEMORY_AGENT", "HIGH_VALUE_VEHICLE_ADDITION"],
            final_answer: "Multi-Agent coordination completed successfully.",
            plan: [
                { step_id: "STEP_1_PLANNER", agent_id: "PLANNING_AGENT", agent_name: "Planning Agent", task_description: "Decompose goal", status: "COMPLETED" },
                { step_id: "STEP_2_RAG", agent_id: "RAG_AGENT", agent_name: "RAG Agent", task_description: "Retrieve underwriting terms", status: "COMPLETED" },
                { step_id: "STEP_3_MEMORY", agent_id: "MEMORY_AGENT", agent_name: "Memory Agent", task_description: "Load customer facts", status: "COMPLETED" },
                { step_id: "STEP_4_DOMAIN", agent_id: "HIGH_VALUE_VEHICLE_ADDITION", agent_name: "Vehicle Addition Agent", task_description: "Execute endorsement", status: "COMPLETED" }
            ],
            handoffs: [
                { from_agent: "PLANNING_AGENT", to_agent: "RAG_AGENT", payload_type: "POLICY_QUERY", summary: "Request policy rules" },
                { from_agent: "RAG_AGENT", to_agent: "DOMAIN_AGENT", payload_type: "UNDERWRITING_TERMS", summary: "Transferred 3 clauses" }
            ]
        };
    },

    async resumeMasRun(runId, note) {
        await new Promise(r => setTimeout(r, 150));
        return {
            success: true,
            run_id: runId,
            status: "COMPLETED",
            completed_agents: ["PLANNING_AGENT", "RAG_AGENT", "MEMORY_AGENT", "AUTO_INSURANCE_CLAIM"],
            final_answer: "Multi-Agent run resumed from checkpoint successfully.",
            message: `[Mock] Multi-Agent run '${runId}' successfully resumed.`
        };
    }
};

/**
 * Unified API Client Interface
 * Transparently delegates to RealApiAdapter or MockApiAdapter based on current API mode.
 */
export const HarborstoneApi = {
    getMode: () => getApiMode(),
    setMode: (mode) => setApiMode(mode),
    getHealth: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getHealth() : MockApiAdapter.getHealth()),
    getStats: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getStats() : MockApiAdapter.getStats()),
    getAgents: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getAgents() : MockApiAdapter.getAgents()),
    getMcpTools: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getMcpTools() : MockApiAdapter.getMcpTools()),
    getAgentTools: (agentId) => (CURRENT_API_MODE === "real" ? RealApiAdapter.getAgentTools(agentId) : MockApiAdapter.getAgentTools(agentId)),
    attachAgentTool: (agentId, toolName) => (CURRENT_API_MODE === "real" ? RealApiAdapter.attachAgentTool(agentId, toolName) : MockApiAdapter.attachAgentTool(agentId, toolName)),
    detachAgentTool: (agentId, toolName) => (CURRENT_API_MODE === "real" ? RealApiAdapter.detachAgentTool(agentId, toolName) : MockApiAdapter.detachAgentTool(agentId, toolName)),
    sendChat: (payload) => (CURRENT_API_MODE === "real" ? RealApiAdapter.sendChat(payload) : MockApiAdapter.sendChat(payload)),
    getRagDocs: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getRagDocs() : MockApiAdapter.getRagDocs()),
    addRagDoc: (doc) => (CURRENT_API_MODE === "real" ? RealApiAdapter.addRagDoc(doc) : MockApiAdapter.addRagDoc(doc)),
    deleteRagDoc: (docId) => (CURRENT_API_MODE === "real" ? RealApiAdapter.deleteRagDoc(docId) : MockApiAdapter.deleteRagDoc(docId)),
    getHitlRequests: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getHitlRequests() : MockApiAdapter.getHitlRequests()),
    resolveHitlRequest: (requestId, decision, notes, decidedBy) => (CURRENT_API_MODE === "real" ? RealApiAdapter.resolveHitlRequest(requestId, decision, notes, decidedBy) : MockApiAdapter.resolveHitlRequest(requestId, decision, notes, decidedBy)),
    getTickets: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getTickets() : MockApiAdapter.getTickets()),
    getTicket: (ticketId) => (CURRENT_API_MODE === "real" ? RealApiAdapter.getTicket(ticketId) : MockApiAdapter.getTicket(ticketId)),
    resolveTicket: (ticketId, note) => (CURRENT_API_MODE === "real" ? RealApiAdapter.resolveTicket(ticketId, note) : MockApiAdapter.resolveTicket(ticketId, note)),
    resumeRun: (runId, note) => (CURRENT_API_MODE === "real" ? RealApiAdapter.resumeRun(runId, note) : MockApiAdapter.resumeRun(runId, note)),
    getMasRuns: () => (CURRENT_API_MODE === "real" ? RealApiAdapter.getMasRuns() : MockApiAdapter.getMasRuns()),
    getMasRun: (runId) => (CURRENT_API_MODE === "real" ? RealApiAdapter.getMasRun(runId) : MockApiAdapter.getMasRun(runId)),
    resumeMasRun: (runId, note) => (CURRENT_API_MODE === "real" ? RealApiAdapter.resumeMasRun(runId, note) : MockApiAdapter.resumeMasRun(runId, note))
};
