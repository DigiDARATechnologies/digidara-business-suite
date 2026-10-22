import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import api from "../api/client.js";
import { LegalPolicyPage } from "../components/legal/LegalPolicies.jsx";

const DEFAULT_SUPPORT_EMAIL = "support@digidaraaiagents.com";

export default function PublicInfo({ kind }) {
  const navigate = useNavigate();
  const [support, setSupport] = useState({ email: DEFAULT_SUPPORT_EMAIL });

  useEffect(() => {
    if (kind !== "support") return undefined;
    api.get("/public/support")
      .then(({ data }) => setSupport({ ...data, email: data?.email || DEFAULT_SUPPORT_EMAIL }))
      .catch(() => {});
    return undefined;
  }, [kind]);

  if (kind === "terms" || kind === "privacy") {
    return <LegalPolicyPage activePolicy={kind} onPolicyChange={(policy) => navigate(`/${policy}`)} />;
  }

  const email = support.email || DEFAULT_SUPPORT_EMAIL;
  const mailto = `mailto:${email}?subject=${encodeURIComponent("DigiDARA AI Powered CRM support request")}`;

  return <main className="account-public">
    <Link to="/">DigiDARA AI Powered CRM</Link>
    <h1>Customer support</h1>
    <p>For login, account access, workspace administration or data-related requests, contact:</p>
    <a className="support-email-link" href={mailto}>Email customer support: {email}</a>
    <nav><Link to="/login">Login</Link></nav>
  </main>;
}
