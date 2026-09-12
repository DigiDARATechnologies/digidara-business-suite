"""
ai_website_assistant.py
========================
Bridge module: exports AIWebsiteAssistant from the core service layer.
Keeping the service modular allows swapping the underlying implementation
(e.g. switching LLM providers) without touching route code.
"""
from services.ai_hr_service import AIWebsiteAssistant  # noqa: F401

__all__ = ["AIWebsiteAssistant"]
