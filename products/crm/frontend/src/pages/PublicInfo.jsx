import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import api from "../api/client.js";

const DEFAULT_SUPPORT_EMAIL = "support@digidaratechnologies.com";

export default function PublicInfo({ kind }) {
  const [support, setSupport] = useState({ email: DEFAULT_SUPPORT_EMAIL });

  useEffect(() => {
    api.get("/public/support")
      .then(({ data }) => setSupport({ ...data, email: data?.email || DEFAULT_SUPPORT_EMAIL }))
      .catch(() => {});
  }, []);

  const title = kind === "support" ? "Customer support" : kind === "terms" ? "Terms of Service" : "Privacy Policy";
  const email = support.email || DEFAULT_SUPPORT_EMAIL;
  const mailto = `mailto:${email}?subject=${encodeURIComponent("DigiDARA CRM support request")}`;

  return <main className="account-public">
    <Link to="/">DigiDARA CRM</Link>
    <h1>{title}</h1>
    {kind !== "support" && <p>This policy is awaiting approval for publication. Please contact us for the current service terms or privacy information before registering.</p>}
    <p>For login, account access, workspace administration or data-related requests, contact:</p>
    <a className="support-email-link" href={mailto}>Email customer support: {email}</a>
    <nav><Link to="/login">Login</Link>{kind !== "support" && <> · <Link to="/support">Support</Link></>}</nav>
  </main>;
}
