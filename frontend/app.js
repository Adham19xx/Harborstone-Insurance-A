/**
 * Harborstone Insurance Platform — Interactive Application Controller
 */

import { HarborstoneApi, setApiMode, getApiMode } from "./api.js";

// Application State
const state = {
    currentView: "user-chat-view",
    agentType: "state_graph",
    selectedStateGraph: "AUTO_INSURANCE_CLAIM",
    planningMethod: "dynamic",
    ragMode: "hybrid",
    activeAgents: [],
    mcpTools: [],
    ragDocs: [],
    hitlRequests: [],
    tickets: [],
    messages: []
};

// ==========================================================================
// Initialization
// ==========================================================================
document.addEventListener("DOMContentLoaded", () => {
    initNavigation();
    initModeSwitcher();
    initAgentSelector();
    initChat();
    initModals();
    refreshAllData();
});

// Toast Notification
function showToast(message, type = "success") {
    const container = document.getElementById("toast-container");
    const toast = document.createElement("div");
    toast.className = `toast ${type}`;
    const icon = type === "success" ? "fa-circle-check" : "fa-circle-exclamation";
    toast.innerHTML = `<i class="fa-solid ${icon}"></i> <span>${message}</span>`;
    container.appendChild(toast);
    setTimeout(() => {
        toast.remove();
    }, 4000);
}

// ==========================================================================
// View & Navigation Management
// ==========================================================================
function initNavigation() {
    const navItems = document.querySelectorAll(".nav-item[data-view]");
    const viewTitles = {
        "user-chat-view": { title: "User Chat Platform", subtitle: "Execute State Graphs, Planning Algorithms, and Knowledge Retrieval" },
        "admin-overview-view": { title: "Admin Overview & Health", subtitle: "System-wide metrics, service status, and live diagnostics" },
        "admin-agents-view": { title: "Agent Registry & MCP Tools", subtitle: "Inspect agents and manage attached FastMCP tools" },
        "admin-rag-view": { title: "RAG Knowledge Base", subtitle: "Upload, inspect, and delete underwriting policy documents" },
        "admin-hitl-view": { title: "Human-in-the-Loop Approvals", subtitle: "Review and resolve paused state-graph decisions" },
        "admin-tickets-view": { title: "Failure Tickets & Checkpoint Recovery", subtitle: "Investigate failures and resume runs from safe checkpoints" }
    };

    navItems.forEach(item => {
        item.addEventListener("click", () => {
            const targetView = item.getAttribute("data-view");
            if (!targetView) return;

            navItems.forEach(n => n.classList.remove("active"));
            item.classList.add("active");

            document.querySelectorAll(".view-panel").forEach(p => p.classList.remove("active"));
            const panel = document.getElementById(targetView);
            if (panel) panel.classList.add("active");

            state.currentView = targetView;
            const meta = viewTitles[targetView] || { title: "Harborstone Platform", subtitle: "" };
            document.getElementById("current-view-title").textContent = meta.title;
            document.getElementById("current-view-subtitle").textContent = meta.subtitle;

            // Load data when switching to admin views
            if (targetView.startsWith("admin-")) {
                loadAdminDataForView(targetView);
            }
        });
    });

    document.getElementById("btn-refresh-all").addEventListener("click", () => {
        refreshAllData();
        showToast("Data refreshed successfully");
    });
}

// Transport Mode Switcher
function initModeSwitcher() {
    const btnReal = document.getElementById("btn-mode-real");
    const btnMock = document.getElementById("btn-mode-mock");
    const label = document.getElementById("current-mode-label");
    const statusText = document.getElementById("system-status-text");

    function updateUi(mode) {
        if (mode === "real") {
            btnReal.classList.add("active");
            btnMock.classList.remove("active");
            label.textContent = "REAL API";
            label.style.color = "var(--accent-emerald)";
            statusText.textContent = "Real Backend Active";
        } else {
            btnReal.classList.remove("active");
            btnMock.classList.add("active");
            label.textContent = "MOCK API";
            label.style.color = "var(--accent-amber)";
            statusText.textContent = "Mock Adapter Active";
        }
    }

    updateUi(getApiMode());

    btnReal.addEventListener("click", () => {
        setApiMode("real");
        updateUi("real");
        showToast("Switched to Real Backend REST API");
        refreshAllData();
    });

    btnMock.addEventListener("click", () => {
        setApiMode("mock");
        updateUi("mock");
        showToast("Switched to Mock API Adapter", "warning");
        refreshAllData();
    });
}

// ==========================================================================
// Agent Selector & Configuration
// ==========================================================================
function initAgentSelector() {
    const selectType = document.getElementById("select-agent-type");
    const selectGraph = document.getElementById("select-state-graph");
    const selectPlanning = document.getElementById("select-planning-method");
    const selectRag = document.getElementById("select-rag-mode");

    const groupGraph = document.getElementById("group-state-graph");
    const groupPlanning = document.getElementById("group-planning");
    const groupRag = document.getElementById("group-rag");

    const previewTitle = document.getElementById("preview-agent-title");
    const previewDesc = document.getElementById("preview-agent-desc");
    const previewTags = document.getElementById("preview-agent-tags");
    const chatHeaderName = document.getElementById("chat-header-agent-name");
    const sidebarBadge = document.getElementById("sidebar-agent-badge");

    const agentMetadata = {
        state_graph: {
            AUTO_INSURANCE_CLAIM: {
                title: "Auto Claim Investigation Agent",
                desc: "ReAct evidence checklist, policy coverage verification, deductible assessment, and HITL routing.",
                tags: ["Constrained ReAct", "Policy RAG", "Checkpointing", "HITL Pause"],
                badge: "G1 Claim ReAct"
            },
            POLICY_CANCELLATION: {
                title: "Policy Cancellation & Retention Agent",
                desc: "Tree of Thoughts search for retention incentives, pro-rata refund calculations via FastMCP.",
                tags: ["Tree of Thoughts", "Policy RAG", "Pro-Rata Refund MCP", "Retention Engine"],
                badge: "G2 Cancel ToT"
            },
            HIGH_VALUE_VEHICLE_ADDITION: {
                title: "High-Value Vehicle Addition Agent",
                desc: "Task decomposition for vessel registration, valuation surveys, and actuarial premium deltas.",
                tags: ["Task Decomposition", "Constrained ReAct", "Vessel MCP", "Actuarial Delta"],
                badge: "G3 Vessel Decomp"
            }
        },
        planning: {
            title: "Autonomous Marine Planning Agent",
            desc: "Coordinates multi-step insurance workflows using DAGs, PS, ToT, Grounded LATS, and Reflexion.",
            tags: ["Dynamic DAG", "Plan-and-Solve", "Tree of Thoughts", "Grounded LATS", "Self-Refine"],
            badge: "Planning DAG"
        },
        rag: {
            title: "Harborstone Knowledge & Policy RAG",
            desc: "Multi-architecture retrieval system combining dense vector search, BM25, and Self-RAG verification.",
            tags: ["Chroma Vector DB", "BM25 Hybrid", "Reciprocal Rank Fusion", "Self-RAG Verifier"],
            badge: "Policy RAG"
        },
        memory: {
            title: "Multi-Layer Agent Memory System",
            desc: "Short-term transcript buffer, scratchpad, episodic router, and semantic fact consolidation.",
            tags: ["Short-term Buffer", "Scratchpad Store", "Episodic Router", "Fact Consolidation"],
            badge: "Memory Router"
        }
    };

    function updatePreview() {
        const type = selectType.value;
        state.agentType = type;
        state.selectedStateGraph = selectGraph.value;
        state.planningMethod = selectPlanning.value;
        state.ragMode = selectRag.value;

        // Toggle sub-selectors
        groupGraph.style.display = type === "state_graph" ? "flex" : "none";
        groupPlanning.style.display = type === "planning" ? "flex" : "none";
        groupRag.style.display = type === "rag" ? "flex" : "none";

        let meta;
        if (type === "state_graph") {
            meta = agentMetadata.state_graph[state.selectedStateGraph];
        } else {
            meta = agentMetadata[type];
        }

        if (meta) {
            previewTitle.innerHTML = `<i class="fa-solid fa-shield-halved" style="color: var(--primary-blue);"></i> ${meta.title}`;
            previewDesc.textContent = meta.desc;
            previewTags.innerHTML = meta.tags.map(t => `<span class="tag">${t}</span>`).join("");
            chatHeaderName.textContent = meta.title;
            sidebarBadge.textContent = meta.badge;
        }
    }

    selectType.addEventListener("change", updatePreview);
    selectGraph.addEventListener("change", updatePreview);
    selectPlanning.addEventListener("change", updatePreview);
    selectRag.addEventListener("change", updatePreview);

    // Presets
    const presetSelect = document.getElementById("select-preset-query");
    const inputField = document.getElementById("chat-input-field");
    presetSelect.addEventListener("change", () => {
        const val = presetSelect.value;
        if (val === "claim_normal") {
            selectType.value = "state_graph";
            selectGraph.value = "AUTO_INSURANCE_CLAIM";
            inputField.value = "Submit storm damage repair claim of $7,500 with photos and police report.";
        } else if (val === "claim_hitl") {
            selectType.value = "state_graph";
            selectGraph.value = "AUTO_INSURANCE_CLAIM";
            inputField.value = "Submit severe hull puncture claim of $14,500 for Yacht Sea Breeze.";
        } else if (val === "cancel_tot") {
            selectType.value = "state_graph";
            selectGraph.value = "POLICY_CANCELLATION";
            inputField.value = "I would like to cancel my marine policy #201. Please calculate my refund.";
        } else if (val === "vehicle_yacht") {
            selectType.value = "state_graph";
            selectGraph.value = "HIGH_VALUE_VEHICLE_ADDITION";
            inputField.value = "Endorse new 2018 Sea Ray Yacht ($450,000) onto customer policy #201.";
        } else if (val === "planning_goal") {
            selectType.value = "planning";
            selectPlanning.value = "dynamic";
            inputField.value = "Add 2019 Azimut Yacht ($650k) to policy, calculate premium change, check underwriting rules, and structure notification.";
        } else if (val === "rag_terms") {
            selectType.value = "rag";
            selectRag.value = "hybrid";
            inputField.value = "What are Harborstone's policy terms for engine failure coverage?";
        }
        updatePreview();
    });

    updatePreview();
}

// ==========================================================================
// User Chat Controller
// ==========================================================================
function initChat() {
    const inputField = document.getElementById("chat-input-field");
    const sendBtn = document.getElementById("btn-send-message");
    const clearBtn = document.getElementById("btn-clear-chat");
    const messagesContainer = document.getElementById("messages-container");

    async function handleSend() {
        const message = inputField.value.trim();
        if (!message) return;

        inputField.value = "";
        inputField.disabled = true;
        sendBtn.disabled = true;

        // Append User Message
        appendMessage({ role: "user", text: message, timestamp: new Date().toLocaleTimeString() });

        // Append Loading Message
        const loadingId = `loading-${Date.now()}`;
        const loadingEl = document.createElement("div");
        loadingEl.className = "message-item assistant";
        loadingEl.id = loadingId;
        loadingEl.innerHTML = `
            <div class="message-avatar">⚓</div>
            <div class="message-body">
                <div class="message-bubble">
                    <i class="fa-solid fa-spinner fa-spin"></i> Executing <strong>${state.selectedStateGraph}</strong>...
                </div>
            </div>
        `;
        messagesContainer.appendChild(loadingEl);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;

        try {
            const payload = {
                message,
                agent_type: state.agentType,
                selected_agent: state.selectedStateGraph,
                planning_method: state.planningMethod,
                rag_mode: state.ragMode,
                context: {
                    amount: message.includes("14,500") ? 14500.0 : 7500.0,
                    customer_id: 101,
                    policy_id: 201,
                    claim_id: 301,
                    vessel_id: 401
                }
            };

            const response = await HarborstoneApi.sendChat(payload);
            document.getElementById(loadingId)?.remove();

            appendMessage({
                role: "assistant",
                text: response.response,
                runId: response.run_id,
                latency: response.latency_ms,
                history: response.history,
                planSteps: response.plan_steps,
                hitlPending: response.hitl_pending,
                hitlRequest: response.hitl_request,
                timestamp: new Date().toLocaleTimeString()
            });

            // Update stats if HITL or run triggered
            refreshOverviewStats();

        } catch (err) {
            document.getElementById(loadingId)?.remove();
            appendMessage({
                role: "assistant",
                text: `❌ **Execution Error**: ${err.message}`,
                timestamp: new Date().toLocaleTimeString(),
                isError: true
            });
            showToast(err.message, "error");
        } finally {
            inputField.disabled = false;
            sendBtn.disabled = false;
            inputField.focus();
        }
    }

    sendBtn.addEventListener("click", handleSend);
    inputField.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && !e.shiftKey) {
            e.preventDefault();
            handleSend();
        }
    });

    clearBtn.addEventListener("click", () => {
        messagesContainer.innerHTML = `
            <div class="message-item assistant">
                <div class="message-avatar">⚓</div>
                <div class="message-body">
                    <div class="message-bubble">Conversation cleared. Ready for new marine insurance queries.</div>
                    <div class="message-meta"><span>Reset at ${new Date().toLocaleTimeString()}</span></div>
                </div>
            </div>
        `;
    });
}

function appendMessage({ role, text, runId, latency, history, planSteps, hitlPending, hitlRequest, timestamp, isError }) {
    const container = document.getElementById("messages-container");
    const msg = document.createElement("div");
    msg.className = `message-item ${role}`;

    const formattedText = formatMarkdown(text);
    let traceHtml = "";

    // If State Graph events exist
    if (history && history.length > 0) {
        traceHtml += `
            <div class="trace-accordion">
                <details>
                    <summary class="trace-summary"><i class="fa-solid fa-code-branch"></i> Execution Trace (${history.length} State Transitions)</summary>
                    <div class="trace-content">
                        ${history.map(ev => `
                            <div class="trace-event">
                                <span class="tag">${ev.type}</span>
                                <span>${ev.from_state || "START"} &rarr; <strong>${ev.to_state || "STATE"}</strong>: ${ev.message || ""}</span>
                            </div>
                        `).join("")}
                    </div>
                </details>
            </div>
        `;
    }

    // If Planning DAG steps exist
    if (planSteps && planSteps.length > 0) {
        traceHtml += `
            <div class="trace-accordion">
                <details open>
                    <summary class="trace-summary"><i class="fa-solid fa-diagram-project"></i> DAG Sub-Task Execution (${planSteps.length} Tasks)</summary>
                    <div class="trace-content">
                        ${planSteps.map(st => `
                            <div class="trace-event">
                                <span class="tag">${st.step_id}</span>
                                <span>${st.task} &bull; <em>[${st.algorithm}]</em> &bull; <strong style="color: var(--accent-emerald);">${st.status}</strong></span>
                            </div>
                        `).join("")}
                    </div>
                </details>
            </div>
        `;
    }

    // If HITL is pending on this message
    if (hitlPending && hitlRequest) {
        traceHtml += `
            <div style="margin-top: 10px; padding: 12px; background: rgba(245, 158, 11, 0.1); border: 1px solid var(--accent-amber); border-radius: var(--radius-md);">
                <div style="font-weight: 700; color: var(--accent-amber); font-size: 12.5px; margin-bottom: 6px;">
                    <i class="fa-solid fa-triangle-exclamation"></i> Action Required: Human-in-the-Loop Approval
                </div>
                <div style="font-size: 12px; color: var(--text-primary); margin-bottom: 8px;">
                    ${hitlRequest.reason}
                </div>
                <div style="display: flex; gap: 8px;">
                    <button class="btn-sm btn-approve" onclick="handleDirectHitl('${hitlRequest.request_id}', 'APPROVE')"><i class="fa-solid fa-check"></i> Approve Claim</button>
                    <button class="btn-sm btn-reject" onclick="handleDirectHitl('${hitlRequest.request_id}', 'REJECT')"><i class="fa-solid fa-xmark"></i> Reject Claim</button>
                </div>
            </div>
        `;
    }

    msg.innerHTML = `
        <div class="message-avatar">${role === "user" ? "👤" : "⚓"}</div>
        <div class="message-body">
            <div class="message-bubble" style="${isError ? 'border-color: var(--accent-rose); background: rgba(244, 63, 94, 0.1);' : ''}">
                ${formattedText}
                ${traceHtml}
            </div>
            <div class="message-meta">
                <span>${timestamp}</span>
                ${runId ? `<span>&bull; Run: ${runId}</span>` : ""}
                ${latency ? `<span>&bull; ${latency}ms</span>` : ""}
            </div>
        </div>
    `;

    container.appendChild(msg);
    container.scrollTop = container.scrollHeight;
}

window.handleDirectHitl = async function(requestId, decision) {
    try {
        await HarborstoneApi.resolveHitlRequest(requestId, decision, "Resolved directly from chat window");
        showToast(`HITL Request ${requestId} ${decision}ED`);
        refreshAllData();
    } catch (e) {
        showToast(e.message, "error");
    }
};

// Simple Markdown formatting helper
function formatMarkdown(text) {
    if (!text) return "";
    return text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.*?)\*/g, "<em>$1</em>")
        .replace(/`([^`]+)`/g, "<code style='background: rgba(0,0,0,0.3); padding: 2px 5px; border-radius: 4px;'>$1</code>")
        .replace(/^> (.*$)/gim, "<blockquote style='border-left: 3px solid var(--primary-blue); padding-left: 10px; margin: 6px 0; color: var(--text-secondary);'>$1</blockquote>")
        .replace(/\n/g, "<br>");
}

// ==========================================================================
// Admin Data & View Handlers
// ==========================================================================
async function refreshAllData() {
    await refreshOverviewStats();
    await loadAdminAgents();
    await loadAdminMcpTools();
    await loadAdminRagDocs();
    await loadAdminHitlRequests();
    await loadAdminTickets();
}

async function loadAdminDataForView(viewId) {
    if (viewId === "admin-overview-view") refreshOverviewStats();
    if (viewId === "admin-agents-view") { await loadAdminAgents(); await loadAdminMcpTools(); }
    if (viewId === "admin-rag-view") loadAdminRagDocs();
    if (viewId === "admin-hitl-view") loadAdminHitlRequests();
    if (viewId === "admin-tickets-view") loadAdminTickets();
}

async function refreshOverviewStats() {
    try {
        const stats = await HarborstoneApi.getStats();
        document.getElementById("stat-agents").textContent = stats.registered_agents || 6;
        document.getElementById("stat-mcp-tools").textContent = stats.available_mcp_tools || 9;
        document.getElementById("stat-pending-hitl").textContent = stats.pending_hitl_requests || 0;
        document.getElementById("stat-open-tickets").textContent = stats.open_tickets || 0;
        document.getElementById("hitl-pending-count").textContent = stats.pending_hitl_requests || 0;
        document.getElementById("tickets-open-count").textContent = stats.open_tickets || 0;
    } catch (e) {
        console.warn("Failed to refresh stats:", e);
    }
}

// 1. Agents & MCP Tools
async function loadAdminAgents() {
    const tbody = document.getElementById("admin-agents-tbody");
    try {
        const agents = await HarborstoneApi.getAgents();
        state.activeAgents = agents;
        tbody.innerHTML = agents.map(ag => `
            <tr>
                <td><strong>${ag.name}</strong><br><small style="color: var(--text-muted);">${ag.id}</small></td>
                <td><span class="tag">${ag.category}</span></td>
                <td><span class="badge-status active">${ag.status}</span></td>
                <td>
                    <div class="tag-list">
                        ${ag.attached_tools && ag.attached_tools.length > 0 
                            ? ag.attached_tools.map(t => `<span class="tag" style="background: rgba(16, 185, 129, 0.15); color: var(--accent-emerald); border-color: rgba(16, 185, 129, 0.3);">${t} <i class="fa-solid fa-xmark" style="cursor:pointer; margin-left: 4px;" onclick="handleDetachTool('${ag.id}', '${t}')"></i></span>`).join("")
                            : `<em style="color: var(--text-muted);">None attached</em>`}
                    </div>
                </td>
                <td>
                    <button class="btn-sm btn-resolve" onclick="openAttachToolModal('${ag.id}', '${ag.name}')">
                        <i class="fa-solid fa-plus"></i> Attach MCP Tool
                    </button>
                </td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="5" style="color: var(--accent-rose);">Error loading agents: ${e.message}</td></tr>`;
    }
}

async function loadAdminMcpTools() {
    const tbody = document.getElementById("admin-mcp-tbody");
    try {
        const tools = await HarborstoneApi.getMcpTools();
        state.mcpTools = tools;
        tbody.innerHTML = tools.map(t => `
            <tr>
                <td><strong style="color: var(--primary-blue); font-family: monospace;">${t.name}</strong></td>
                <td><span class="tag">${t.category || "General"}</span></td>
                <td>${t.description}</td>
                <td><code style="font-size: 11px;">${JSON.stringify(t.parameters || {})}</code></td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="4" style="color: var(--accent-rose);">Error loading MCP tools: ${e.message}</td></tr>`;
    }
}

window.openAttachToolModal = function(agentId, agentName) {
    document.getElementById("attach-target-agent-id").value = agentId;
    document.getElementById("attach-tool-modal-title").textContent = `Attach MCP Tool to ${agentName}`;
    const select = document.getElementById("select-mcp-tool-to-attach");
    select.innerHTML = state.mcpTools.map(t => `<option value="${t.name}">${t.name} (${t.category})</option>`).join("");
    document.getElementById("modal-attach-tool").classList.add("active");
};

window.handleDetachTool = async function(agentId, toolName) {
    try {
        await HarborstoneApi.detachAgentTool(agentId, toolName);
        showToast(`Tool '${toolName}' detached from ${agentId}`);
        await loadAdminAgents();
    } catch (e) {
        showToast(e.message, "error");
    }
};

// 2. RAG Documents
async function loadAdminRagDocs() {
    const tbody = document.getElementById("admin-rag-tbody");
    try {
        const docs = await HarborstoneApi.getRagDocs();
        state.ragDocs = docs;
        tbody.innerHTML = docs.map(d => `
            <tr>
                <td><strong style="font-family: monospace; color: var(--primary-blue);">${d.id}</strong></td>
                <td><span class="tag">${d.category}</span></td>
                <td>${d.type || "Policy"}</td>
                <td style="max-width: 380px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${d.content}</td>
                <td>
                    <button class="btn-sm btn-reject" onclick="handleDeleteRagDoc('${d.id}')">
                        <i class="fa-solid fa-trash"></i> Delete
                    </button>
                </td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="5" style="color: var(--accent-rose);">Error loading RAG documents: ${e.message}</td></tr>`;
    }
}

window.handleDeleteRagDoc = async function(docId) {
    if (!confirm(`Are you sure you want to delete chunk '${docId}' from the vector store?`)) return;
    try {
        await HarborstoneApi.deleteRagDoc(docId);
        showToast(`Document ${docId} deleted from knowledge base`);
        await loadAdminRagDocs();
    } catch (e) {
        showToast(e.message, "error");
    }
};

// 3. HITL Approvals
async function loadAdminHitlRequests() {
    const tbody = document.getElementById("admin-hitl-tbody");
    try {
        const requests = await HarborstoneApi.getHitlRequests();
        state.hitlRequests = requests;
        tbody.innerHTML = requests.map(r => `
            <tr>
                <td><strong style="color: var(--primary-blue);">${r.request_id}</strong></td>
                <td><span class="tag">${r.graph_name}</span><br><small style="color: var(--text-muted);">${r.run_id}</small></td>
                <td>${r.reason}</td>
                <td><span class="badge-status ${r.status.toLowerCase()}">${r.status}</span></td>
                <td><small style="color: var(--text-muted);">${r.created_at ? new Date(r.created_at).toLocaleTimeString() : "Just now"}</small></td>
                <td>
                    ${r.status === "PENDING" ? `
                        <div style="display: flex; gap: 6px;">
                            <button class="btn-sm btn-approve" onclick="handleAdminHitlDecision('${r.request_id}', 'APPROVE')"><i class="fa-solid fa-check"></i> Approve</button>
                            <button class="btn-sm btn-reject" onclick="handleAdminHitlDecision('${r.request_id}', 'REJECT')"><i class="fa-solid fa-xmark"></i> Reject</button>
                        </div>
                    ` : `<span style="color: var(--text-muted); font-size: 12px;"><i class="fa-solid fa-lock"></i> Resolved (${r.decision || "Done"})</span>`}
                </td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="6" style="color: var(--accent-rose);">Error loading HITL queue: ${e.message}</td></tr>`;
    }
}

window.handleAdminHitlDecision = async function(requestId, decision) {
    const notes = prompt(`Enter resolution notes for decision '${decision}':`, `Approved by Admin via Dashboard`);
    if (notes === null) return;
    try {
        await HarborstoneApi.resolveHitlRequest(requestId, decision, notes);
        showToast(`HITL Request ${requestId} marked as ${decision}ED`);
        await loadAdminHitlRequests();
        refreshOverviewStats();
    } catch (e) {
        showToast(e.message, "error");
    }
};

// 4. Failure Tickets & Checkpoint Resume
async function loadAdminTickets() {
    const tbody = document.getElementById("admin-tickets-tbody");
    try {
        const tickets = await HarborstoneApi.getTickets();
        state.tickets = tickets;
        tbody.innerHTML = tickets.map(t => `
            <tr>
                <td><strong style="color: var(--primary-blue); font-family: monospace;">${t.ticket_id}</strong></td>
                <td><small style="color: var(--text-muted);">${t.run_id}</small></td>
                <td><span class="tag" style="background: rgba(244, 63, 94, 0.15); color: var(--accent-rose); border-color: rgba(244, 63, 94, 0.3);">${t.failed_node}</span></td>
                <td><strong>${t.failure_type}</strong></td>
                <td style="max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">${t.error_message}</td>
                <td><span class="badge-status ${t.status.toLowerCase()}">${t.status}</span></td>
                <td>
                    ${t.status !== "RESOLVED" ? `
                        <button class="btn-sm btn-resolve" onclick="openResolveTicketModal('${t.ticket_id}', '${t.run_id}')">
                            <i class="fa-solid fa-play"></i> Resolve & Resume
                        </button>
                    ` : `<span style="color: var(--accent-emerald); font-size: 12px;"><i class="fa-solid fa-circle-check"></i> Recovered</span>`}
                </td>
            </tr>
        `).join("");
    } catch (e) {
        tbody.innerHTML = `<tr><td colspan="7" style="color: var(--accent-rose);">Error loading tickets: ${e.message}</td></tr>`;
    }
}

window.openResolveTicketModal = function(ticketId, runId) {
    document.getElementById("resolve-target-ticket-id").value = ticketId;
    document.getElementById("resolve-target-run-id").value = runId;
    document.getElementById("ticket-resolution-note").value = `Investigated failure in ${ticketId}; resuming run from checkpoint version.`;
    document.getElementById("modal-resolve-ticket").classList.add("active");
};

// ==========================================================================
// Modal Actions
// ==========================================================================
function initModals() {
    // Close modal buttons
    document.querySelectorAll(".btn-close-modal").forEach(btn => {
        btn.addEventListener("click", () => {
            const modalId = btn.getAttribute("data-modal");
            document.getElementById(modalId)?.classList.remove("active");
        });
    });

    // Save RAG Document
    document.getElementById("btn-open-add-doc-modal")?.addEventListener("click", () => {
        document.getElementById("modal-add-doc").classList.add("active");
    });

    document.getElementById("btn-save-doc")?.addEventListener("click", async () => {
        const title = document.getElementById("doc-input-title").value.trim();
        const category = document.getElementById("doc-input-category").value.trim() || "Underwriting";
        const content = document.getElementById("doc-input-content").value.trim();

        if (!content) {
            showToast("Document content is required", "error");
            return;
        }

        try {
            await HarborstoneApi.addRagDoc({ title, category, content });
            showToast("Document chunk indexed into RAG vector store");
            document.getElementById("modal-add-doc").classList.remove("active");
            document.getElementById("doc-input-title").value = "";
            document.getElementById("doc-input-content").value = "";
            await loadAdminRagDocs();
        } catch (e) {
            showToast(e.message, "error");
        }
    });

    // Attach MCP Tool Confirmation
    document.getElementById("btn-confirm-attach-tool")?.addEventListener("click", async () => {
        const agentId = document.getElementById("attach-target-agent-id").value;
        const toolName = document.getElementById("select-mcp-tool-to-attach").value;

        try {
            await HarborstoneApi.attachAgentTool(agentId, toolName);
            showToast(`Tool '${toolName}' attached to ${agentId}`);
            document.getElementById("modal-attach-tool").classList.remove("active");
            await loadAdminAgents();
        } catch (e) {
            showToast(e.message, "error");
        }
    });

    // Resolve Failure Ticket & Resume Run
    document.getElementById("btn-confirm-resolve-ticket")?.addEventListener("click", async () => {
        const ticketId = document.getElementById("resolve-target-ticket-id").value;
        const runId = document.getElementById("resolve-target-run-id").value;
        const note = document.getElementById("ticket-resolution-note").value.trim();

        try {
            // 1. Resolve Ticket
            await HarborstoneApi.resolveTicket(ticketId, note);
            // 2. Resume Run from Checkpoint
            const res = await HarborstoneApi.resumeRun(runId, note);

            showToast(`Run ${runId} successfully resumed from checkpoint!`, "success");
            document.getElementById("modal-resolve-ticket").classList.remove("active");
            await loadAdminTickets();
            refreshOverviewStats();
        } catch (e) {
            showToast(e.message, "error");
        }
    });
}
