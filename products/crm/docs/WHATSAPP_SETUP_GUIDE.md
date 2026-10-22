# WhatsApp manual setup hints — 22 October 2026

CRM Settings > Company & Integrations > WhatsApp Business provides an Open Meta App Dashboard link and four compact information icons beside WABA ID, App ID, Phone number ID and Access token.

The former seven-step guide and always-visible field hints were removed at the user's request. Each icon shows only a short field-specific hint on hover or keyboard focus, and opens on tap/click for mobile. Escape, leaving the hint, moving focus away, or clicking outside dismisses it. Tooltips stay within the viewport. Input labels remain separately associated with inputs; info buttons do not sit inside labels.

Meta app link: https://developers.facebook.com/apps/

No credentials, save behavior, backend endpoints, Meta settings, webhook routing, subscriptions or signup flows were changed. Access token input remains masked. Temporary-token and system-user instructions are condensed into its hint; full permissions and detailed setup remain in Meta's dashboard/documentation.

Verification for compact revision: npm run build passed. Mocked browser check passed all four hover hints, keyboard focus and Escape, mobile tap/outside dismissal, tooltip hoverability and bounds, Meta link, correct input label association, password input and no writes. Desktop preview visually reviewed at voice-profile-review-20261021/crm-whatsapp-compact-desktop.png. Use external Playwright via PLAYWRIGHT_MODULE and node frontend/scripts/whatsapp-setup-guide.browser.cjs against local frontend port5177. No browser dependency added to product.

Backend was unchanged in both revisions. Full CRM command python -m unittest discover -s tests -p "test_*.py" passed 567 tests in 505.757s for the preceding guidance revision; not repeated for this frontend-only compact revision.

Fresh worktree feat/crm-whatsapp-setup-guide-20261022 was based on origin/product/crm_latest e1b093a9. All changes scoped to products/crm/. No push, deployment, Meta authorization or real messages performed.

Push preparation: rebased the compact help change onto origin/product/crm_latest 8e9ce0a, preserving teammate onboarding/campaign improvements, Settings help links and whatsapp-integration anchor. Resolved only overlapping imports/WhatsApp form markup; no teammate behavior removed. Production build and browser check passed again after rebase. CRM workflow now includes automatic deployment after backend/frontend/Docker CI (server was already at8e9ce0a). User authorized push.

Connected Products follow-up: added compact information icons beside Connected Products, Voice AI and Automation. Hints explain single-use/expired codes, the destination product settings and the CRM Leads sync buttons. Reuses the existing hover/focus/tap component; no connection or import behavior changed. Production build and mocked browser checks passed, including product-specific instructions, mobile viewport bounds, dismissal and no API writes. Browser script defaults to port 5178 (override TEST_URL). Not pushed or deployed.
