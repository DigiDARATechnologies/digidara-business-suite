"""Pause / resume for an agent.

A paused agent never calls the AI (so nothing is billed). Customers who write in
get the owner's away message instead -- typically "call us on ..." -- and every
message is still stored, so the owner can follow up from the Leads tab.
"""
from models import Agent

DEFAULT_AWAY_MESSAGE = (
    "Thanks for reaching out! Our assistant is taking a short break right now. "
    "Please contact us directly and our team will get back to you as soon as possible."
)

MAX_AWAY_MESSAGE_CHARS = 600


def away_message(agent: Agent) -> str:
    """What a customer is told while the agent is paused."""
    return (agent.paused_message or "").strip() or DEFAULT_AWAY_MESSAGE
