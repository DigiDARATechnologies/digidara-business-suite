# DigiDARA Business Suite

DigiDARA Business Suite is a collection of standalone business
products designed for small and medium businesses.

## Products

- CRM
- WhatsApp Automation
- Voice AI Agent
- Instagram Automation
- Messenger Automation
- Web Chatbot
- People
- Finance

Each product can operate independently.

Products can also communicate with each other through documented
APIs and events to form the DigiDARA Business Suite.

## AI Manager

DigiDARA AI Manager will eventually provide a unified intelligence
and orchestration layer across the enabled DigiDARA products.

It will be able to understand business context, analyze data,
recommend actions, plan workflows and execute approved actions
through controlled product capabilities.

## Development Direction

Existing Products
→ Product Audit
→ Git + Git Flow
→ CI
→ CD
→ Docker
→ Common Architecture
→ Continued Product Development
→ Business Suite Integration
→ Common SaaS Platform
→ AI Manager
→ Scale

## Repository Principle

Products remain independently developed and deployable.

Shared SaaS capabilities should be implemented centrally rather than
recreated independently inside each product.

Cross-product communication should use documented APIs, events and
integration contracts rather than direct access to another product's
internal database.