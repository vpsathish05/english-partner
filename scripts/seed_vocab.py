"""Seed the vocab table with enterprise IT consulting terms.

Categories from the coaching domain rules:
- Commercial: contracts, pricing, procurement
- Delivery: project execution, governance
- Risk & Business Case: financials, compliance, architecture

Run: python scripts/seed_vocab.py
"""

import asyncio
from datetime import date

# Ensure project root is importable
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.db.engine import SessionFactory
from app.db.models import Vocab

TERMS = [
    # --- Commercial ---
    ("RFP", "Request for Proposal — formal document asking vendors to submit a bid for a defined scope of work.", "commercial"),
    ("RFI", "Request for Information — pre-procurement questionnaire to understand vendor capabilities before issuing an RFP.", "commercial"),
    ("RFQ", "Request for Quotation — asks vendors for pricing on a clearly specified deliverable, less open than an RFP.", "commercial"),
    ("MSA", "Master Services Agreement — umbrella contract governing the overall relationship; individual projects run under SOWs beneath it.", "commercial"),
    ("SOW", "Statement of Work — defines deliverables, timelines, acceptance criteria, and commercial terms for a specific engagement.", "commercial"),
    ("T&M", "Time and Materials — billing model where the client pays for actual hours plus expenses; risk sits with the client.", "commercial"),
    ("Fixed price", "Delivery model where the vendor commits to a total cost for defined scope; risk sits with the vendor.", "commercial"),
    ("Capped T&M", "Hybrid: T&M billing with a ceiling; vendor absorbs overruns beyond the cap.", "commercial"),
    ("Rate card", "Published table of day/hour rates per role and seniority level, referenced by SOWs.", "commercial"),
    ("Change request", "Formal document proposing a change to agreed scope, timeline, or cost — requires sign-off before work begins.", "commercial"),
    ("Change control", "The governance process around raising, assessing, approving, and tracking change requests.", "commercial"),
    ("Sign-off", "Formal written acceptance that a deliverable or milestone meets its criteria — transfers risk.", "commercial"),
    ("Milestone", "A contractually significant checkpoint; often triggers a payment or a gate decision.", "commercial"),
    ("PO", "Purchase Order — the client's internal authorisation to spend; no PO means no invoice gets paid.", "commercial"),

    # --- Delivery ---
    ("RAID log", "Risks, Assumptions, Issues, Dependencies register — the programme's living risk and blocker tracker.", "delivery"),
    ("SLA", "Service Level Agreement — measurable commitments (uptime, response time) with penalties for breach.", "delivery"),
    ("OLA", "Operational Level Agreement — internal SLA between teams that underpins the external SLA.", "delivery"),
    ("SteerCo", "Steering Committee — senior governance forum that makes go/no-go decisions and resolves escalations.", "delivery"),
    ("Escalation matrix", "Documented chain: who to escalate to, at what severity, within what timeframe.", "delivery"),
    ("RACI", "Responsible, Accountable, Consulted, Informed — clarifies who does what so nothing falls between chairs.", "delivery"),
    ("BAU", "Business As Usual — steady-state operations after a project delivers; the run team.", "delivery"),
    ("UAT", "User Acceptance Testing — the client's own testing to confirm the system meets their requirements before go-live.", "delivery"),
    ("Cutover", "The controlled transition from old system to new — often a weekend with a rollback plan.", "delivery"),
    ("Hypercare", "Intensive support period immediately after go-live, typically 2-4 weeks with elevated staffing.", "delivery"),
    ("Go-live", "The moment the new system starts serving real users in production.", "delivery"),
    ("NFRs", "Non-Functional Requirements — performance, security, availability, scalability constraints the system must meet.", "delivery"),
    ("Programme", "A collection of related projects managed together for benefits a single project couldn't deliver alone.", "delivery"),
    ("Dependency", "Something another team/project must deliver before your work can proceed — a scheduling constraint.", "delivery"),
    ("Ramp-up", "Planned increase in team size as a project moves from design into build.", "delivery"),
    ("Ramp-down", "Planned reduction as delivery completes and transitions to BAU.", "delivery"),
    ("Onshore", "Team members located in the same country as the client.", "delivery"),
    ("Offshore", "Team members in a lower-cost geography (typically India, Eastern Europe).", "delivery"),
    ("FTE", "Full-Time Equivalent — a unit of staffing capacity (1 FTE = one person full time).", "delivery"),
    ("Utilisation", "Percentage of a consultant's time billed to a client vs total available time; bench is unbilled.", "delivery"),

    # --- Risk & Business Case ---
    ("Business case", "Document justifying investment: problem, options, costs, benefits, risks, recommendation.", "risk"),
    ("ROI", "Return on Investment — net benefit divided by cost; the number the CFO looks at.", "risk"),
    ("TCO", "Total Cost of Ownership — full lifecycle cost including licence, infra, support, training, decommissioning.", "risk"),
    ("KPI", "Key Performance Indicator — the metric that tells you whether the initiative is succeeding.", "risk"),
    ("Technical debt", "Shortcuts taken during delivery that increase future maintenance cost; must be quantified to get funding.", "risk"),
    ("DR", "Disaster Recovery — the plan and infrastructure for restoring service after a major failure.", "risk"),
    ("RTO", "Recovery Time Objective — maximum acceptable downtime after a disaster.", "risk"),
    ("RPO", "Recovery Point Objective — maximum acceptable data loss measured in time (e.g., 15 minutes).", "risk"),
    ("GDPR", "General Data Protection Regulation — EU/UK data protection law; non-compliance fines up to 4% of global revenue.", "risk"),
    ("DPA", "Data Processing Agreement — contract addendum specifying how a processor handles personal data under GDPR.", "risk"),
    ("DPIA", "Data Protection Impact Assessment — mandatory risk assessment for high-risk processing activities.", "risk"),
    ("Data residency", "Legal requirement that data stays within a specific geographic boundary (e.g., UK data stays in UK).", "risk"),
    ("Audit trail", "Immutable log of who did what and when — required for compliance and incident investigation.", "risk"),
    ("PoC", "Proof of Concept — minimal build to test technical feasibility before committing budget.", "risk"),
    ("Pilot", "Limited real-world deployment (e.g., one site) to validate assumptions before full rollout.", "risk"),
    ("MVP", "Minimum Viable Product — smallest useful release that delivers value and generates learning.", "risk"),
]


async def seed():
    async with SessionFactory() as db:
        # Check existing terms to avoid duplicates
        existing = await db.execute(select(Vocab.term))
        existing_terms = {row[0].lower() for row in existing.all()}

        added = 0
        for term, meaning, _category in TERMS:
            if term.lower() in existing_terms:
                continue
            db.add(Vocab(
                term=term,
                meaning=meaning,
                added_on=date.today(),
                used_for_real=False,
            ))
            added += 1

        await db.commit()
        print(f"Seeded {added} vocab terms ({len(existing_terms)} already existed).")
        print(f"Total terms in DB: {added + len(existing_terms)}")


if __name__ == "__main__":
    asyncio.run(seed())
