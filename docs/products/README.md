# Product Documentation

Each DigiDARA product should have a documented current-state audit
before major architectural changes are made.

## Required Information

For each product, document:

1. Product purpose
2. Existing features
3. Existing screens
4. Backend architecture
5. APIs
6. Database/models
7. External integrations
8. Authentication
9. Authorization
10. Background jobs/workers
11. Environment variables
12. Deployment process
13. Known bugs
14. Incomplete functionality
15. Technical debt
16. Current limitations

## Verification Rule

Do not assume a feature exists because it appears in the UI.

Verify the complete flow:

Frontend
→ API
→ Business Logic
→ Database
→ External Provider

## Product Documents

- CRM
- WhatsApp Automation
- Voice AI Agent
- Instagram Automation
- Messenger Automation
- Web Chatbot
- People
- Finance