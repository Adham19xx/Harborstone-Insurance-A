import asyncio
import sys

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
if hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8', errors='replace')

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

# ==========================================
# 1. Event & Callback Handlers
# ==========================================

def progress_callback(progress: float, total: float | None):
    """Progress tracking notification handler"""
    percentage = (progress / total) * 100 if total else progress
    print(f"⏳ [Server Progress]: {percentage:.0f}% completed...")

def handle_list_changed_notification():
    """Dynamic tool list changed notification handler"""
    print("\n🔔 [Protocol Notification]: Received notifications/tools/list_changed! Server tool capabilities updated.")

# ==========================================
# 2. Agent Execution Loop
# ==========================================

async def run_harborstone_agent():
    print("🚀 Starting Harborstone Insurance MCP Agent Client...\n")

    # A) Define MCP server connection parameters over Stdio
    server_params = StdioServerParameters(
        command=sys.executable,
        args=["mcp_server/server.py"], 
        env=None
    )

    # B) Open Stdio connection channel
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            
            # ----------------------------------------------------
            # Step 1: Handshake & Capability Negotiation
            # ----------------------------------------------------
            print("--- 1. Handshake & Capability Negotiation ---")
            init_result = await session.initialize()
            print(f"✅ Connected successfully to server: {init_result.serverInfo.name}")
            
            capabilities = init_result.capabilities
            print(f"📋 Available Capabilities: Tools={bool(capabilities.tools)}, Resources={bool(capabilities.resources)}, Prompts={bool(capabilities.prompts)}\n")

            # ----------------------------------------------------
            # Step 2: Read Resources (Static & Dynamic)
            # ----------------------------------------------------
            print("--- 2. Reading Static & Dynamic Resources ---")
            
            # Resource 1: Policy Terms
            terms_resource = await session.read_resource("harborstone://policies/terms/marine-hull")
            print("📜 [Resource 1 - Marine Hull Policy Terms]:")
            print(terms_resource.contents[0].text)

            # Resource 2: Pending Claims Summary
            pending_claims = await session.read_resource("harborstone://claims/pending-summary")
            print("\n📊 [Resource 2 - Pending Claims from Database]:")
            print(pending_claims.contents[0].text)
            print()

            # ----------------------------------------------------
            # Step 3: Fetch & Use Pre-built Prompts
            # ----------------------------------------------------
            print("--- 3. Fetching Pre-built Prompt Templates ---")
            prompt_data = await session.get_prompt("draft_claim_investigation", arguments={"claim_id": "3"})
            print("💡 [Generated Prompt for Claim #3 Investigation]:")
            print(prompt_data.messages[0].content.text)
            print()

            # ----------------------------------------------------
            # Step 4: Execute Long-Running Tool with Progress Tracking
            # ----------------------------------------------------
            print("--- 4. Executing Risk Audit Tool (Progress Tracking) ---")
            audit_response = await session.call_tool(
                "audit_high_risk_policies",
                arguments={}
            )
            print(f"🎯 [Tool Output]: {audit_response.content[0].text}\n")

            # ----------------------------------------------------
            # Step 5: Authorization & Human Elicitation
            # ----------------------------------------------------
            print("--- 5. Authorization & Human-in-the-Loop Elicitation ---")
            
            # Attempt 1: Reject Customer Support role
            print("🔒 [Attempt 1]: Requesting approval under 'Customer Support' role...")
            unauth_res = await session.call_tool(
                "approve_claim",
                arguments={"claim_id": 3, "user_role": "Customer Support"}
            )
            print(f"🛡️ [Server Response]: {unauth_res.content[0].text}\n")

            # Role Escalation
            print("🔄 [Role Escalation]: Upgrading active role to 'Claims Officer'...")
            role_res = await session.call_tool(
                "switch_user_role",
                arguments={"new_role": "Claims Officer"}
            )
            print(f"📣 [Server Response]: {role_res.content[0].text}")
            handle_list_changed_notification()
            print()

            # Attempt 2: High-value claim ($38,000) triggering Human Elicitation
            print("⚠️ [Attempt 2]: Requesting approval for Claim #3 exceeding safe threshold ($38,000)...")
            
            print("\n" + "="*60)
            print("🛑 [Server Elicitation Alert]: Claim #3 amount is $38,000.00.")
            user_input = input("Do you confirm payout approval from the database? (yes/no): ").strip().lower()
            print("="*60 + "\n")

            if user_input in ["yes", "y"]:
                approve_res = await session.call_tool(
                    "approve_claim",
                    arguments={"claim_id": 3, "user_role": "Claims Officer"}
                )
                print(f"🎉 [Final Result]: {approve_res.content[0].text}")
            else:
                print("❌ Operation cancelled by human decision.")

if __name__ == "__main__":
    asyncio.run(run_harborstone_agent())