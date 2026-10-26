# Voice AI guided tour

New workspace signup marks a pending tour only when the signup response requires_workspace_setup is true (manual registration defaults to true for older API responses). Existing sign-in responses do not mark a tour. The Settings destination and business-name/greeting setup remain unchanged.

The tour is a native modal dialog with a highlighted, inert page target. Next/Back navigate read-only pages without clicking controls. The 13 administrator steps cover business name, greeting preview, overview, customers, campaigns, workspace knowledge, Playground, bulk lists, call history, leads, billing, Settings and Help. The initial signup tour returns to the original Settings setup after completion or Skip. It never saves a name, generates audio, sends chat, starts a batch, creates a payment or places a call.

Completion, skip and active step are stored locally using a versioned workspace/user key. Refresh resumes an active tour. Existing accounts remain silent until Restart tour in Account > Help or Start guided tour in Help Center. State is local to the browser; no new server-side onboarding gate or database migration. Corrupt/unavailable storage fails safely. Logout does not erase another workspace's tour state.

Agent replays filter steps using existing page/action permissions and omit administrator-only Settings and billing. Native dialog focus trapping, Escape-to-skip, keyboard buttons, responsive cards, viewport clipping, resize/scroll/DOM-change measurement and observer cleanup are implemented. Mobile navigation closes when a tour starts.

CRM reference: deployed CRM b10fa84 source was checked; no tour component or source match existed there. This tour follows its Help visual style and uses Voice AI-specific content rather than claiming a direct tour-code port.
