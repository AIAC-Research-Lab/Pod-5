"""Customer email notification dispatcher (SMTP or structured mock mode)."""

from __future__ import annotations

import asyncio
import html
import os
import smtplib
from datetime import datetime, timezone
from email.message import EmailMessage
from typing import Any


def build_decision_email(
    *,
    holder_email: str,
    holder_name: str,
    policy_number: str,
    session_id: str,
    final_decision: str,
    payout_breakdown: dict[str, Any] | None = None,
    reviewer_notes: str | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    """Build tailored HTML and plain-text email payloads for a claim decision."""
    decision_upper = final_decision.strip().upper()
    payout = payout_breakdown or {}
    claimed_amount = float(payout.get("claimed_amount", 0.0) or 0.0)
    deductible = float(payout.get("deductible", 0.0) or 0.0)
    coverage_limit = float(payout.get("coverage_limit", 0.0) or 0.0)
    net_payable = float(payout.get("net_payable_estimate", 0.0) or 0.0)

    if decision_upper == "APPROVED":
        subject = f"Claim Approved — Policy {policy_number} (Ref: {session_id[:8]})"
        next_steps = (
            f"Your approved payout of ${net_payable:,.2f} will be disbursed to your "
            "registered bank account within 3-5 business days."
        )
    else:
        subject = f"Claim Decision Update — Policy {policy_number} (Ref: {session_id[:8]})"
        next_steps = (
            "If you believe this decision was made in error or have additional "
            "supporting documentation, you may submit an appeal within 30 days."
        )

    notes_section = reviewer_notes.strip() if reviewer_notes else (reasoning or "N/A")

    text_body = (
        f"Dear {holder_name},\n\n"
        f"We have completed the review of your insurance claim (Session: {session_id}) "
        f"under policy {policy_number}.\n\n"
        f"Final Decision: {decision_upper}\n"
        f"Claimed Amount: ${claimed_amount:,.2f}\n"
        f"Deductible: ${deductible:,.2f}\n"
        f"Coverage Limit: ${coverage_limit:,.2f}\n"
        f"Net Payable Estimate: ${net_payable:,.2f}\n\n"
        f"Reviewer Notes:\n{notes_section}\n\n"
        f"Next Steps:\n{next_steps}\n\n"
        "Sincerely,\nClaims Adjudication Team\n"
    )

    safe_name = html.escape(holder_name)
    safe_policy = html.escape(policy_number)
    safe_session = html.escape(session_id)
    safe_decision = html.escape(decision_upper)
    safe_notes = html.escape(notes_section)
    safe_next = html.escape(next_steps)
    badge_color = "#16a34a" if decision_upper == "APPROVED" else "#dc2626"

    html_body = f"""<!DOCTYPE html>
<html>
  <body style="font-family: Arial, sans-serif; color: #1f2937; line-height: 1.5;">
    <div style="max-width: 600px; margin: 0 auto; border: 1px solid #e5e7eb; border-radius: 8px; padding: 24px;">
      <h2 style="margin-top: 0;">Insurance Claim Decision Notice</h2>
      <p>Dear {safe_name},</p>
      <p>
        We have completed the review of your claim under policy
        <strong>{safe_policy}</strong> (Reference: <code>{safe_session}</code>).
      </p>
      <p>
        <strong>Final Decision:</strong>
        <span style="display: inline-block; padding: 4px 10px; border-radius: 4px; color: #fff; background: {badge_color}; font-weight: bold;">
          {safe_decision}
        </span>
      </p>
      <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
        <tr><td style="padding: 6px 0; border-bottom: 1px solid #f3f4f6;">Claimed Amount</td><td style="text-align: right; border-bottom: 1px solid #f3f4f6;">${claimed_amount:,.2f}</td></tr>
        <tr><td style="padding: 6px 0; border-bottom: 1px solid #f3f4f6;">Policy Deductible</td><td style="text-align: right; border-bottom: 1px solid #f3f4f6;">${deductible:,.2f}</td></tr>
        <tr><td style="padding: 6px 0; border-bottom: 1px solid #f3f4f6;">Coverage Limit</td><td style="text-align: right; border-bottom: 1px solid #f3f4f6;">${coverage_limit:,.2f}</td></tr>
        <tr><td style="padding: 8px 0; font-weight: bold;">Net Payable Estimate</td><td style="text-align: right; font-weight: bold;">${net_payable:,.2f}</td></tr>
      </table>
      <p><strong>Reviewer Notes:</strong><br/>{safe_notes}</p>
      <p><strong>Next Steps:</strong><br/>{safe_next}</p>
      <hr style="border: none; border-top: 1px solid #e5e7eb; margin: 20px 0;" />
      <p style="font-size: 12px; color: #6b7280;">Claims Adjudication Team</p>
    </div>
  </body>
</html>"""

    return {
        "recipient": holder_email,
        "subject": subject,
        "text_body": text_body,
        "html_body": html_body,
    }


def _send_smtp_sync(payload: dict[str, Any]) -> None:
    host = os.getenv("SMTP_HOST", "localhost")
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_FROM", "claims@insurance-agent.local").strip()

    msg = EmailMessage()
    msg["Subject"] = payload["subject"]
    msg["From"] = sender
    msg["To"] = payload["recipient"]
    msg.set_content(payload["text_body"])
    msg.add_alternative(payload["html_body"], subtype="html")

    with smtplib.SMTP(host, port, timeout=10) as server:
        if user and password:
            server.starttls()
            server.login(user, password)
        server.send_message(msg)


async def send_decision_email(
    *,
    holder_email: str,
    holder_name: str,
    policy_number: str,
    session_id: str,
    final_decision: str,
    payout_breakdown: dict[str, Any] | None = None,
    reviewer_notes: str | None = None,
    reasoning: str | None = None,
) -> dict[str, Any]:
    """Dispatch the decision email via SMTP or structured mock mode."""
    payload = build_decision_email(
        holder_email=holder_email,
        holder_name=holder_name,
        policy_number=policy_number,
        session_id=session_id,
        final_decision=final_decision,
        payout_breakdown=payout_breakdown,
        reviewer_notes=reviewer_notes,
        reasoning=reasoning,
    )
    mode = os.getenv("EMAIL_MODE", "mock").strip().lower()
    dispatched_at = datetime.now(timezone.utc).isoformat()

    if mode == "smtp":
        await asyncio.to_thread(_send_smtp_sync, payload)
        status = "smtp_dispatched"
    else:
        status = "mock_dispatched"

    return {
        "mode": mode,
        "status": status,
        "recipient": payload["recipient"],
        "subject": payload["subject"],
        "text_body": payload["text_body"],
        "html_body": payload["html_body"],
        "dispatched_at": dispatched_at,
    }
