# Sidebar communication active link — 23 October 2026

Customer Communication links to /communication and WhatsApp messages links to
/communication/whatsapp. React Router's default prefix matching marked both as
active on WhatsApp, creating two adjacent highlighted rows.

Customer Communication now uses NavLink end matching. Other sidebar routes retain
their existing nested-route matching. No messaging or permission behavior changed.

Verification: npm run build passed. Mocked browser navigation passed on both pages
and with query strings at widths 1920, 1280 and 390. Exactly one active/aria-current
item was asserted; desktop row bounds did not overlap; no browser runtime errors.
No real messaging requests were made. Backend unchanged; its suite was not rerun.
