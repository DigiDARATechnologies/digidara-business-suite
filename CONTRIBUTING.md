# Contributing to DigiDARA Business Suite

## Development Principles

1. Do not rewrite an existing product from scratch without approval.
2. Preserve existing product functionality during migration/readiness work.
3. Do not add unrelated business features as part of the initial migration.
4. Keep every product independently usable and deployable.
5. Follow the common DigiDARA architecture standards.
6. Do not commit secrets, API keys, passwords or credentials.
7. Do not directly access another product's internal database.
8. Use documented APIs or events for cross-product communication.
9. Document API and database changes that affect other products.
10. Keep CI checks passing before merging changes.
11. Keep Docker and deployment configuration reproducible.
12. Cross-product architectural changes must be reviewed before implementation.

## Branching

Product branches are used during the initial migration and stabilization phase.

Examples:

- product/crm
- product/whatsapp
- product/voice-ai
- product/instagram
- product/messenger
- product/web-chatbot
- product/people
- product/finance

Feature and fix branches should be created from the relevant product branch
during this phase.

Example:

product/whatsapp
→ feature/catalog-automation
→ Pull Request
→ product/whatsapp

## Commit Messages

Use clear commit messages.

Examples:

feat: add catalog automation flow
fix: resolve webhook processing error
chore: add Docker configuration
ci: add WhatsApp CI pipeline
docs: update product architecture