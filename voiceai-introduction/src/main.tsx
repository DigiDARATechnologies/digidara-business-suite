import React from "react";
import { createRoot } from "react-dom/client";
import "@fontsource/inter/400.css";
import "@fontsource/inter/500.css";
import "@fontsource/inter/600.css";
import "@fontsource/inter/700.css";
import "@fontsource/inter/800.css";
import { LandingPage } from "./LandingPage";
import {
  ContactPage, FeaturesPage, HelpPage, HowItWorksPage, LanguagesPage, NotFound, PricingPage, SecurityPage, UseCasePage, UseCasesPage,
} from "./pages";
import { PrivacyPage, TermsPage } from "./legal";
import "../../shared/typography.css";
import "./site.css";

/** Tiny path router: each page is its own URL under /voiceai/. */
function App() {
  const base = import.meta.env.BASE_URL.replace(/\/$/, "");
  const path = window.location.pathname.replace(base, "").replace(/^\/+|\/+$/g, "");
  if (path === "") return <LandingPage />;
  if (path === "pricing") return <PricingPage />;
  if (path === "features") return <FeaturesPage />;
  if (path === "how-it-works") return <HowItWorksPage />;
  if (path === "languages") return <LanguagesPage />;
  if (path === "security") return <SecurityPage />;
  if (path === "use-cases") return <UseCasesPage />;
  if (path.startsWith("use-cases/")) return <UseCasePage id={path.split("/")[1]} />;
  if (path === "help") return <HelpPage />;
  if (path === "contact") return <ContactPage />;
  if (path === "privacy") return <PrivacyPage />;
  if (path === "terms") return <TermsPage />;
  return <NotFound />;
}

createRoot(document.getElementById("root")!).render(<App />);
