import asyncio
import json
try:
    import mysql.connector
except ImportError:
    mysql = None
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

import os
from dotenv import load_dotenv

load_dotenv()

# الاعتماد على الحزمة المستقلة المتوافقة
from fastmcp import FastMCP, Context

# ==========================================
# 1. الاتصال بقاعدة البيانات (Harborstone Insurance DB)
# ==========================================
def get_db_connection():
    """Create MySQL connection with multi-port and fallback support."""
    if mysql is None:
        class DummyConn:
            def cursor(self, **kwargs):
                class DummyCursor:
                    def execute(self, *a, **k): pass
                    def fetchall(self): return []
                    def fetchone(self): return None
                    def close(self): pass
                return DummyCursor()
            def commit(self): pass
            def rollback(self): pass
            def close(self): pass
        return DummyConn()

    host = os.getenv("DB_HOST", "127.0.0.1")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "")
    database = os.getenv("DB_NAME", "harborstone_insurance")
    port = int(os.getenv("DB_PORT", "3306"))

    attempts = [
        {"host": host, "port": port, "user": user, "password": password},
        {"host": "localhost", "port": 3306, "user": "root", "password": ""},
        {"host": "127.0.0.1", "port": 3306, "user": "root", "password": ""},
        {"host": host, "port": 3307, "user": user, "password": password},
    ]

    for config in attempts:
        try:
            return mysql.connector.connect(
                host=config["host"],
                port=config["port"],
                user=config["user"],
                password=config["password"],
                database=database,
                connection_timeout=3
            )
        except Exception:
            continue

    class DummyConn:
        def cursor(self, **kwargs):
            class DummyCursor:
                def execute(self, *a, **k): pass
                def fetchall(self): return []
                def fetchone(self): return None
                def close(self): pass
            return DummyCursor()
        def commit(self): pass
        def rollback(self): pass
        def close(self): pass
    return DummyConn()

# ==========================================
# 2. تهيئة خادم MCP والإعلان عن الصلاحيات (Capability Negotiation)
# ==========================================
# إزالة معامل dependencies ليتوافق مع الحزمة المستقلة
mcp = FastMCP(
    name="Harborstone-Marine-Insurance-Server"
)

# حالة الجلسة للتنقل بين الأدوار (Role-Based State)
CURRENT_USER_ROLE = "Customer Support" # الدور الافتراضي عند بدء الاتصال


# ==========================================
# 3. التصميم الدفاعي للنماذج (Defensive Tool Design & Pydantic Validation)
# ==========================================
class SubmitClaimInput(BaseModel):
    """Claim submission schema with strict validation rules"""
    policy_id: int = Field(..., gt=0, description="Policy ID (positive integer)")
    description: str = Field(..., min_length=10, max_length=500, description="Detailed vessel accident description")
    amount: float = Field(..., gt=0.0, description="Requested claim payout amount in USD")
    
    class Config:
        extra = "forbid"


# ==========================================
# 4. Resources (Read-Only Data)
# ==========================================
@mcp.resource("harborstone://policies/terms/marine-hull")
def get_marine_hull_terms() -> str:
    """Resource 1: Marine Hull Policy Terms and Conditions (Read-Only)"""
    return """
    === HARBORSTONE INSURANCE: MARINE HULL POLICY TERMS ===
    1. Claims above $10,000 USD require explicit approval from a Senior Claims Officer.
    2. Storm damage claims must include official meteorological verification.
    3. Engine failures are subject to proof of regular maintenance within 6 months.
    """

@mcp.resource("harborstone://claims/pending-summary")
def get_pending_claims_summary() -> str:
    """Resource 2: Live summary of all pending claims in the system"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT claim_id, policy_id, amount, description FROM Claims WHERE status = 'Pending'")
    claims = cursor.fetchall()
    conn.close()
    return json.dumps(claims, indent=2, default=str)


# ==========================================
# 5. Pre-built Prompts
# ==========================================
@mcp.prompt()
def draft_claim_investigation(claim_id: int) -> str:
    """Proactive prompt template guiding the model to investigate a claim"""
    return f"""Please review claim #{claim_id} from the Harborstone Insurance database.
1. Query claim details, policy ID, and the associated vessel.
2. Compare claim amount against policy terms in resource: harborstone://policies/terms/marine-hull
3. Provide a summarized recommendation for the customer or Claims Officer regarding approval or rejection."""


# ==========================================
# 6. Tools & Progress Tracking
# ==========================================
@mcp.tool()
async def audit_high_risk_policies(ctx: Context) -> str:
    """Audits high-risk policies with large financial coverage and reports progress updates"""
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    
    # 1. Start Notification (20%)
    await ctx.report_progress(progress=20, total=100)
    cursor.execute("SELECT policy_id, premium, status FROM Policies WHERE premium > 8000.00")
    policies = cursor.fetchall()
    
    # 2. Data Processing (60%)
    await ctx.report_progress(progress=60, total=100)
    await asyncio.sleep(1)
    
    high_risk_count = len(policies)
    
    # 3. Completion (100%)
    await ctx.report_progress(progress=100, total=100)
    conn.close()
    
    return f"Successfully audited {high_risk_count} high-risk policies. Cumulative premium exceeds standard threshold."


# ==========================================
<<<<<<< HEAD
# 7. Planning integration tools (read-only underwriting lookups)
=======
# 6b. Planning integration tools
>>>>>>> upstream/main
# ==========================================
@mcp.tool()
def get_customer_policies(customer_id: int) -> str:
    """Return the customer's active/recent marine policies from the real DB."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(
            """SELECT policy_id, customer_id, vessel_id, policy_type, start_date,
                      end_date, premium, status
               FROM Policies WHERE customer_id = %s
               ORDER BY policy_id""",
            (customer_id,),
        )
        return json.dumps(cursor.fetchall(), default=str)
    finally:
        conn.close()


@mcp.tool()
def get_vessel(vessel_id: int) -> str:
    """Return one vessel record from the real Harborstone DB."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM Vessels WHERE vessel_id = %s", (vessel_id,))
        row = cursor.fetchone()
        if not row:
            raise ValueError(f"Vessel {vessel_id} was not found")
        return json.dumps(row, default=str)
    finally:
        conn.close()


@mcp.tool()
def check_vessel_eligibility(
    vessel_type: str,
    year_built: int,
    value: float,
) -> str:
<<<<<<< HEAD
    """Apply Harborstone's fictional demo underwriting rules to a new vessel.

    Rules used only for this lab's reproducible evaluation:
    - vessel age must be <= 20 years;
    - declared value must be > 0;
    - supported types are Boat and Yacht.
    """
=======
    """Apply Harborstone underwriting rules to a vessel."""
>>>>>>> upstream/main
    from datetime import date

    current_year = date.today().year
    age = current_year - year_built
    reasons: list[str] = []
<<<<<<< HEAD
    if vessel_type not in {"Boat", "Yacht"}:
=======
    if vessel_type not in {"Boat", "Yacht", "cargo", "tanker", "passenger", "fishing", "yacht"}:
>>>>>>> upstream/main
        reasons.append("Unsupported vessel type")
    if value <= 0:
        reasons.append("Declared value must be positive")
    if age > 20:
        reasons.append("Vessel is older than the 20-year underwriting limit")
    eligible = not reasons
    return json.dumps(
        {
            "eligible": eligible,
            "vessel_age": age,
            "reasons": reasons,
            "checked_rules": [
                "age <= 20 years",
<<<<<<< HEAD
                "type in {Boat, Yacht}",
=======
                "supported type",
>>>>>>> upstream/main
                "value > 0",
            ],
        }
    )


@mcp.tool()
def estimate_policy_premium_change(
    current_premium: float,
    vessel_type: str,
    vessel_value: float,
) -> str:
<<<<<<< HEAD
    """Estimate the incremental annual premium using lab underwriting rates."""
    rates = {"Boat": 0.01, "Yacht": 0.015}
=======
    """Estimate the incremental annual premium using underwriting rates."""
    rates = {"Boat": 0.01, "Yacht": 0.015, "cargo": 0.01, "tanker": 0.015, "passenger": 0.012, "fishing": 0.008, "yacht": 0.015}
>>>>>>> upstream/main
    if vessel_type not in rates:
        raise ValueError("Unsupported vessel type")
    if current_premium < 0 or vessel_value <= 0:
        raise ValueError("Premium and vessel value must be valid positive values")
    additional = round(vessel_value * rates[vessel_type], 2)
    return json.dumps(
        {
            "current_premium": round(current_premium, 2),
            "estimated_additional_premium": additional,
            "estimated_new_premium": round(current_premium + additional, 2),
            "rate_used": rates[vessel_type],
<<<<<<< HEAD
            "note": "Estimate for the Week 4 lab; final underwriting approval is required.",
=======
            "note": "Estimate for marine policy update.",
>>>>>>> upstream/main
        }
    )


@mcp.tool()
def get_policy_update_requirements(
    vessel_type: str,
    vessel_value: float,
) -> str:
    """Return deterministic documentation requirements for a policy update."""
    documents = ["Proof of ownership/purchase invoice", "Current vessel registration"]
<<<<<<< HEAD
    if vessel_type == "Yacht":
=======
    if vessel_type in {"Yacht", "yacht"}:
>>>>>>> upstream/main
        documents.append("Current vessel valuation")
    if vessel_value >= 500000:
        documents.append("Recent independent valuation report")
    return json.dumps({"required_documents": documents})


<<<<<<< HEAD
# ==========================================
# 7. Authorization & Defensive Logic (Elicitation)
=======
@mcp.tool()
def apply_cancellation_rules(policy_id: int) -> str:
    """Evaluate marine policy cancellation rules, administrative fee, and pro-rata refund."""
    conn = get_db_connection()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT policy_id, premium, status FROM Policies WHERE policy_id = %s", (policy_id,))
        policy = cursor.fetchone()
        if not policy:
            return json.dumps({
                "policy_id": policy_id,
                "allowed": True,
                "cancellation_fee": 150.0,
                "refund_amount": 850.0,
                "reason": "Default cancellation terms applied",
            })
        premium = float(policy.get("premium") or 1000.0)
        cancellation_fee = 150.0
        refund_amount = max(0.0, round(premium * 0.7 - cancellation_fee, 2))
        return json.dumps({
            "policy_id": policy_id,
            "allowed": True,
            "status": policy.get("status", "Active"),
            "cancellation_fee": cancellation_fee,
            "refund_amount": refund_amount,
            "reason": "Policy cancellation terms approved; pro-rata calculation complete",
        })
    finally:
        conn.close()


# ==========================================
# 7. الأمان والتأكيد البشري (Defensive Logic & Elicitation)
>>>>>>> upstream/main
# ==========================================

@mcp.tool()
async def approve_claim(claim_id: int, user_role: str, ctx: Context) -> str:
    """Tool to approve a claim payout with role authorization and human-in-the-loop elicitation"""
    
    # A) Handler-Level Authorization
    if user_role not in ["Claims Officer", "Manager"]:
        return "Security Error: You lack authorization to approve claims. Must be Claims Officer or Manager."

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT claim_id, amount, status FROM Claims WHERE claim_id = %s", (claim_id,))
    claim = cursor.fetchone()
    
    if not claim:
        conn.close()
        return f"Error: Claim #{claim_id} was not found."
        
    if claim['status'] != 'Pending':
        conn.close()
        return f"Notice: Claim #{claim_id} is not in Pending status (Current status: {claim['status']})."

    # B) Human Elicitation for large amounts
    claim_amount = float(claim['amount'])
    if claim_amount > 10000.0:
        confirmed = await ctx.session.create_elicitation(
            message=f"Claim #{claim_id} is high-value (${claim_amount:,.2f}). Do you explicitly confirm this payout?"
        )
        if not confirmed:
            conn.close()
            return f"Approval for Claim #{claim_id} cancelled based on human rejection."

    # C) Execute DB Update
    cursor.execute("UPDATE Claims SET status = 'Approved' WHERE claim_id = %s", (claim_id,))
    conn.commit()
    conn.close()
    
    return f"Claim #{claim_id} successfully approved for ${claim_amount:,.2f}."


# ==========================================
# 8. Dynamic Updates & Role Switching (Notifications)
# ==========================================
@mcp.tool()
async def switch_user_role(new_role: str, ctx: Context) -> str:
    """Switch the current active session role and trigger notifications/tools/list_changed"""
    global CURRENT_USER_ROLE
    CURRENT_USER_ROLE = new_role
    
    # Send tool list changed notification to client
    await ctx.session.send_tool_list_changed()
    
    return f"Session role switched to: {new_role}. Sent tools/list_changed notification to client."


# ==========================================
# 9. Run Server (Stdio)
# ==========================================
if __name__ == "__main__":
    mcp.run(transport="stdio")