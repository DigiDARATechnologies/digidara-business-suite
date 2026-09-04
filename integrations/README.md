# DigiDARA Integrations

This directory is where cross-product integration contracts,
API definitions, and event specifications belong once they are written.

**No integration contracts exist yet.** The examples below describe the
intended shape of future cross-product communication, not a currently
implemented pipeline.

Products should communicate through documented interfaces.

Products should not directly access another product's internal
database or internal implementation.

Illustrative examples (target architecture, not yet implemented):

Web Chatbot → LeadCreated → CRM
WhatsApp → LeadQualified → CRM
Voice AI → QualifiedLead → CRM
Finance → PaymentCompleted → Business Suite