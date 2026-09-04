# Contributing to DigiDARA Business Suite

## Development Principles

1. Do not rewrite an existing product from scratch without approval.
2. Preserve existing product functionality during migration and readiness work.
3. Do not add unrelated business features as part of the initial migration.
4. Keep every product independently usable and deployable.
5. Follow the common DigiDARA architecture standards.
6. Never commit secrets, API keys, passwords, credentials, or `.env` files.
7. Do not directly access another product's internal database.
8. Use documented APIs or events for cross-product communication.
9. Document API and database changes that affect other products.
10. Keep CI checks passing and fix failures promptly.
11. Keep Docker and deployment configuration reproducible.
12. Cross-product architectural changes must be discussed and reviewed before implementation.

## Product Branches

Each DigiDARA product has its own dedicated branch:

- `product/crm`
- `product/whatsapp`
- `product/voice-ai`
- `product/instagram`
- `product/messenger`
- `product/web-chatbot`
- `product/people`
- `product/finance`

Developers working on a product should commit and push their changes directly to that product's branch. Normal, product-specific work does not require a feature branch or a pull request.

Examples:

- CRM work → `product/crm`
- WhatsApp work → `product/whatsapp`
- Voice AI work → `product/voice-ai`
- Finance work → `product/finance`

Do not push product-specific changes to another product's branch.

## Product Development Workflow

The standard workflow is:

`Checkout respective product branch → Develop → Test locally → Commit → Push to product branch`

Example:

```text
product/whatsapp
      ↓
Development
      ↓
Local testing
      ↓
Commit
      ↓
Push
      ↓
product/whatsapp
```

## Commit Messages

Use clear, prefixed commit messages.

Examples:

```text
feat: add catalog automation flow
fix: resolve webhook processing error
chore: add Docker configuration
ci: add WhatsApp CI pipeline
docs: update product architecture
test: add coverage for lead assignment
```

## Cross-Product and Common Documentation Changes

`main` holds the shared/common documentation that applies across the
whole Business Suite (root `README.md`, this file, the common
architecture document, and the shared `platform/`, `integrations/`,
`ai-manager/`, and `infrastructure/` READMEs).

Changes to `main`, or any change that affects more than one product
(shared architecture, cross-product contracts, common CI/CD
conventions), should be coordinated and reviewed before pushing — per
principle 12 above. Routine, product-specific work never needs this and
stays entirely on its own product branch.