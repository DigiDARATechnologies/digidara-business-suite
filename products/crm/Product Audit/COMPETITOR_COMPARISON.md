# DigiDARA AI Powered CRM — Competitor Comparison

**Methodology note:** This repository contains no competitor code to inspect, so unlike every
other file in this audit, the competitor columns below are **not** based on code-level evidence
— they reflect well-established, publicly documented capabilities of each platform (standard
product-category knowledge for these seven widely-known CRM vendors), not a code audit. Only the
"DigiDARA AI Powered CRM (this repo)" column carries the same evidence-based rigor as the rest of this
audit — every claim there is traceable to `MASTER_FEATURE_INVENTORY.md` and the source audit
files. Treat the competitor columns as directional context, not a verified fact-check.

| Dimension | DigiDARA AI Powered CRM (this repo) | Zoho CRM | Salesforce | HubSpot | Creatio | MS Dynamics 365 | monday CRM | Freshsales |
|---|---|---|---|---|---|---|---|---|
| CRM foundation (RBAC, activity log, search) | Real 2-layer RBAC, real global search, basic activity log | Mature | Mature, deeply extensible | Mature | Mature, BPM-centric | Mature, enterprise | Mature (built on monday work OS) | Mature |
| Leads | Strong — real scoring, dedup, bulk ops, AI-overlay classification, kanban | Strong | Strong | Strong | Strong | Strong | Strong | Strong |
| Contacts/Customers | Real 360° view, notes/docs, no bulk actions | Strong | Strong | Strong | Strong | Strong | Strong | Strong |
| Sales pipeline / Deals | **No distinct Deal/Opportunity entity** — deal value is a plain lead field | Full opportunity object w/ stages | Full, highly configurable | Full | Full | Full | Full (deal boards) | Full |
| Marketing / Campaigns | **Campaign "send" is fake** (fabricated metrics, no real dispatch); 5 hardcoded audience labels | Real multi-channel campaigns, real segments | Real (via Marketing Cloud) | Real, strong | Real | Real | Basic-to-moderate | Real |
| Email | Real transactional send (Gmail SMTP); no bulk-campaign email actually sent; no open/click tracking | Real, with tracking | Real, with tracking | Real, industry-leading tracking/sequencing | Real | Real | Real (via integrations) | Real |
| WhatsApp | Real Meta Cloud API send + bulk (200 cap) + templates; no inbound delivery-status webhook on CRM side | Real (via Zoho's WhatsApp integration) | Real (via partner integrations) | Real (via integrations) | Partial | Partial | Partial (via integrations) | Real |
| SMS | **Not found** | Real | Real | Real | Real | Real | Real (via integrations) | Real |
| Voice | **Not found** | Real (Zoho Voice) | Real (via integrations) | Real (Sales Hub calling) | Real | Real | Partial | Real (Freshcaller) |
| Customer service / tickets | **Dead schema only** — table exists, no model/route | Real (Zoho Desk integration) | Real (Service Cloud) | Real (Service Hub) | Real (Service module) | Real (Customer Service) | Basic | Real (Freshdesk integration) |
| Automation / workflow engine | Real but narrow — one trigger type (`lead.status_changed`), 4 action types, no scheduler, no visual builder | Strong, visual (Blueprint/Workflow Rules) | Strong, visual (Flow) | Strong, visual (Workflows) | Strong, BPM-grade | Strong (Power Automate) | Moderate, visual | Moderate |
| Analytics / reporting | Real — 14 live SQL aggregate endpoints, no forecasting, no AI-generated persisted reports | Strong, customizable | Strong, deeply customizable | Strong | Strong | Strong | Moderate | Moderate |
| AI (general) | Real Groq-based lead scoring + read-only chat Q&A | Zia AI (predictions, enrichment, conversational) | Einstein AI (predictions, generative) | Breeze AI (content, chat, agents) | Creatio AI (predictive, generative) | Copilot (deeply integrated) | monday AI (limited) | Freddy AI |
| AI agents / autonomous action | **One narrow autonomous action** (lead follow-up nudge send); no general agent | Emerging agentic features | Agentforce (real agentic execution) | Breeze Agents (emerging agentic execution) | Emerging | Copilot agents (real agentic execution in some flows) | Limited | Limited |
| Conversational CRM (chat-operate-the-CRM) | **Read-only Q&A only** — no CRUD/campaign/workflow execution from chat | Emerging, limited execution | Agentforce moving toward this | Emerging | Emerging | Copilot moving toward this | Not a core capability | Not a core capability |
| Integrations | Real but narrow — WhatsApp, Gmail SMTP, Google Places, Groq; no Slack/Zoom/Zapier/calendar | Extensive marketplace | Extensive marketplace (AppExchange) | Extensive marketplace | Moderate marketplace | Extensive (Microsoft ecosystem) | Extensive marketplace | Moderate marketplace |
| Permissions | Real, well-implemented 2-layer RBAC + custom roles | Strong, granular | Very strong, enterprise-grade | Strong | Strong | Very strong | Moderate | Strong |
| SaaS / multi-tenancy | **Not present — confirmed single-tenant** | Native multi-tenant SaaS | Native multi-tenant SaaS | Native multi-tenant SaaS | Native multi-tenant SaaS (+ on-prem option) | Native multi-tenant SaaS (+ on-prem option) | Native multi-tenant SaaS | Native multi-tenant SaaS |
| Subscriptions / billing | **Not present** | Full self-service billing | Full (via CPQ/Billing) | Full self-service billing | Full | Full (via Microsoft billing) | Full self-service billing | Full self-service billing |
| Customization | Fixed schema, no custom fields found | Extensive (custom fields, modules, Deluge scripting) | Extremely extensive (Apex, custom objects) | Extensive | Extensive (low-code platform) | Extremely extensive | Extensive (boards/columns) | Moderate |

---

## Where DigiDARA AI Powered CRM is genuinely competitive or unusual

- **Row-level + page-level RBAC enforced consistently across every route** — this is a more
  disciplined authorization implementation than many early-stage CRM products ship with, and it
  holds up well even against the mature platforms' authorization models in spirit (not in
  configurability/granularity, which the mature platforms far exceed).
- **The read-only AI chat's safety design** (closed tool enum, no native LLM SQL/write access,
  independently-enforced permission scoping applied twice) is a genuinely sound pattern —
  arguably *safer by construction* than platforms that grant their AI agents broader native
  tool-calling before their permission models have matured to match.
- **Real, explainable, non-black-box lead scoring** (deterministic point algorithm with an
  optional LLM overlay, not a pure LLM guess) is a defensible design choice most competitors
  don't expose as transparently.

## Where the gap is largest

- **Multi-tenancy / SaaS**: every listed competitor is a mature, self-service multi-tenant SaaS
  product; DigiDARA AI Powered CRM has no tenant concept at all. This is the single largest structural gap.
- **Conversational/agentic AI execution**: several competitors (Salesforce Agentforce, HubSpot
  Breeze Agents, Dynamics Copilot) are actively shipping AI that can *take actions*, not just
  answer questions — DigiDARA AI Powered CRM's AI Chat is read-only by design, which is safer today but is
  the opposite direction the market is moving.
- **Deal/opportunity modeling, SMS, voice, ticketing**: baseline expected modules in this
  product category that are either absent or dead-schema-only here.
