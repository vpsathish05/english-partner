"""Speaking prompts bank. The bot picks one and shows it before you speak.

Categories match the scenario bank from GOAL-PLAN.md:
- discovery: ask questions, don't propose
- status: update a stakeholder
- pushback: client disagrees, handle it
- translate: explain tech in business terms
- escalation: something broke, stay calm
- saying_no: decline without saying no
"""

import random

PROMPTS = [
    # Discovery
    {
        "category": "Discovery",
        "scenario": "You're meeting a UK retail client for the first time. They say:\n\n"
                    "\"We want to modernise our e-commerce platform.\"\n\n"
                    "Your job: ask questions to understand the problem. Do NOT propose a solution.",
        "rules": "• Ask about the business outcome\n• Ask what's driving this now\n• Ask about constraints\n• Do NOT suggest anything technical",
    },
    {
        "category": "Discovery",
        "scenario": "A banking client says:\n\n"
                    "\"Our month-end reporting takes too long.\"\n\n"
                    "Find out what the real problem is.",
        "rules": "• How long does it take now? What's acceptable?\n• Who is affected?\n• What happens if it's not fixed?",
    },
    {
        "category": "Discovery",
        "scenario": "Client says:\n\n"
                    "\"We need AI in our product.\"\n\n"
                    "They haven't said why. Find out what business problem they're actually solving.",
        "rules": "• Don't assume they need AI\n• Ask what outcome they want\n• Ask how they measure success today",
    },

    # Status update
    {
        "category": "Status Update",
        "scenario": "You're on a call with the client's programme manager. Give a 2-minute status update:\n\n"
                    "- 3 of 5 workstreams on track\n- Data migration is 1 week behind (API dependency)\n- UAT starts in 3 weeks",
        "rules": "• Lead with the headline — don't bury the delay\n• Name the blocker and who owns it\n• Do NOT promise a fix date (route through your delivery lead)",
    },
    {
        "category": "Status Update",
        "scenario": "The client CTO asks: \"How's the project going?\"\n\n"
                    "Reality: mostly fine, but one team member left and handover is incomplete.",
        "rules": "• Be honest but structured\n• Impact first, then plan\n• Don't blame the person who left",
    },

    # Pushback
    {
        "category": "Handling Pushback",
        "scenario": "Client says:\n\n"
                    "\"This is taking too long. Your competitor said they could do it in 4 weeks.\"\n\n"
                    "Respond without getting defensive.",
        "rules": "• Acknowledge their frustration\n• Don't trash the competitor\n• Explain what drives YOUR timeline without over-promising\n• Do NOT give a new date",
    },
    {
        "category": "Handling Pushback",
        "scenario": "Client says:\n\n"
                    "\"We don't have budget for the testing phase. Just skip UAT.\"\n\n"
                    "You cannot agree to this. Decline without saying no.",
        "rules": "• Explain the risk in business terms (not technical)\n• Suggest an alternative (reduced scope UAT)\n• Do NOT just say 'that's not possible'",
    },

    # Translate technical → business
    {
        "category": "Translate to Business",
        "scenario": "Explain to a CFO why a 6-week infrastructure refactor is worth funding.\n\n"
                    "The CFO does not care about code. They care about risk, cost, and revenue.",
        "rules": "• No technical words (no 'microservices', no 'technical debt')\n• Lead with business impact\n• Use money or time as the unit",
    },
    {
        "category": "Translate to Business",
        "scenario": "A non-technical board member asks:\n\n"
                    "\"Why did the system go down last week?\"\n\n"
                    "Explain the outage in terms they understand.",
        "rules": "• Cause → Impact → Fix → Prevention\n• Max 2 minutes\n• No blame, no jargon",
    },
    {
        "category": "Translate to Business",
        "scenario": "Explain why moving from on-premise to cloud is worth the migration cost.\n\n"
                    "Audience: a UK insurance company's operations director.",
        "rules": "• Talk about resilience, speed to market, cost predictability\n• Not about containers or Kubernetes\n• Acknowledge the risk of migration itself",
    },

    # Escalation
    {
        "category": "Escalation",
        "scenario": "A release broke the client's month-end reporting last night. The finance director is on the call.\n\n"
                    "You don't know the root cause yet.",
        "rules": "• Acknowledge impact\n• Do NOT apologise for fault (you don't know the cause yet)\n• Commit to a next update time, not a fix\n• Stay calm — slow voice, steady volume",
    },
    {
        "category": "Escalation",
        "scenario": "Client says (calmly but firmly):\n\n"
                    "\"I'm slightly disappointed with how this has been handled.\"\n\n"
                    "This is British understatement. They are ANGRY. Respond appropriately.",
        "rules": "• Treat this as serious — escalate your reading by one level\n• Play back the impact in their terms\n• Commit to next steps with a time\n• Do NOT say 'I completely understand your frustration'",
    },

    # Saying no
    {
        "category": "Saying No",
        "scenario": "Mid-sprint, the client asks for a new feature that is clearly out of scope.\n\n"
                    "\"Can you also add a dashboard for the executive team?\"",
        "rules": "• Don't say 'no' directly\n• Don't say 'yes'\n• Acknowledge the value of the request\n• Redirect to the change request process",
    },
    {
        "category": "Saying No",
        "scenario": "Client asks you directly: \"When will this be ready?\"\n\n"
                    "You genuinely don't know — it depends on another team.",
        "rules": "• Do NOT guess a date\n• Say you don't know, cleanly\n• Commit to finding out and coming back\n• Give a time by which you'll respond",
    },

    # General fluency
    {
        "category": "Free Speaking",
        "scenario": "Explain what your current project does — as if you're telling a new team member on their first day.\n\n"
                    "2-3 minutes, no preparation.",
        "rules": "• Structure: what it does → who it serves → where it is now\n• Plain language\n• Don't trail off mid-sentence",
    },
    {
        "category": "Free Speaking",
        "scenario": "You're in a lift with your company's CEO. They ask:\n\n"
                    "\"What are you working on?\"\n\n"
                    "You have 60 seconds.",
        "rules": "• One sentence on the what\n• One sentence on why it matters\n• One sentence on where it stands\n• Stop. Don't ramble.",
    },
    {
        "category": "Free Speaking",
        "scenario": "Describe the biggest technical decision you made this year and why you made it.\n\n"
                    "Speak for 3 minutes.",
        "rules": "• Context → options → decision → outcome\n• No filler — if you need to think, pause deliberately\n• Finish every sentence",
    },
]


def get_random_prompt() -> dict:
    """Return a random prompt from the bank."""
    return random.choice(PROMPTS)


def get_prompt_by_category(category: str) -> dict:
    """Return a random prompt from a specific category."""
    matching = [p for p in PROMPTS if p["category"].lower() == category.lower()]
    if not matching:
        return get_random_prompt()
    return matching[0]


def format_prompt(prompt: dict) -> str:
    """Format a prompt for display in Telegram."""
    return (
        f"🎯 {prompt['category']}\n\n"
        f"{prompt['scenario']}\n\n"
        f"Rules:\n{prompt['rules']}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━\n"
        f"Hold mic → speak → release.\n"
        f"I'll score it."
    )
