# DigiDARA Integrations

This directory contains cross-product integration contracts,
API definitions and event specifications.

Products should communicate through documented interfaces.

Products should not directly access another product's internal
database or internal implementation.

Examples:

Web Chatbot → LeadCreated → CRM
WhatsApp → LeadQualified → CRM
Voice AI → QualifiedLead → CRM
Finance → PaymentCompleted → Business Suite