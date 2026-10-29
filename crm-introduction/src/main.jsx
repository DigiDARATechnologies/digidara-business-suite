import React from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/inter/800.css";
import "@fontsource/inter/900.css";
import Landing from "./pages/Landing";
import {
  ContactPage, FeaturesPage, HelpPage, HowItWorksPage, IntegrationsPage, NotFound, PricingPage, PrivacyPage, SecurityPage,
  TermsPage, UseCasePage, UseCasesPage,
} from "./pages.jsx";
import "../../shared/typography.css";
import "./site.css";

/** Tiny path router: each page is its own URL under /crm/. */
function App() {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const path = window.location.pathname.replace(base, "").replace(/^\/+|\/+$/g, "");
  if (path === "") return <Landing />;
  if (path === "pricing") return <PricingPage />;
  if (path === "features") return <FeaturesPage />;
  if (path === "how-it-works") return <HowItWorksPage />;
  if (path === "integrations") return <IntegrationsPage />;
  if (path === "security") return <SecurityPage />;
  if (path === "use-cases") return <UseCasesPage />;
  if (path.startsWith("use-cases/")) return <UseCasePage id={path.split("/")[1]} />;
  if (path === "help") return <HelpPage />;
  if (path === "contact") return <ContactPage />;
  if (path === "privacy") return <PrivacyPage />;
  if (path === "terms") return <TermsPage />;
  return <NotFound />;
}

createRoot(document.getElementById("root")).render(<App />);
