import { IconArrowLeft, IconBook2, IconCheck, IconCopy, IconMail } from "@tabler/icons-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../context/AuthContext.jsx";

const SUPPORT_EMAIL = "support@digidaraaiagents.com";
const TOPICS = [
  "General question",
  "Account and login",
  "Plan and billing",
  "Enterprise plan",
  "CRM setup",
  "WhatsApp and integrations",
  "Feature request",
  "Report a bug",
];

export default function ContactSupport() {
  const { user } = useAuth();
  const location = useLocation();
  const requestedTopic = new URLSearchParams(location.search).get("topic");
  const initialTopic = requestedTopic === "bug" ? "Report a bug" : TOPICS.includes(requestedTopic) ? requestedTopic : TOPICS[0];
  const [name, setName] = useState(user?.name || "");
  const [email, setEmail] = useState(user?.email || "");
  const [topic, setTopic] = useState(initialTopic);
  const [message, setMessage] = useState("");
  const [copied, setCopied] = useState(false);
  const isBugReport = topic === "Report a bug" && requestedTopic === "bug";

  useEffect(() => {
    if (requestedTopic === "bug") setTopic("Report a bug");
    else if (TOPICS.includes(requestedTopic)) setTopic(requestedTopic);
  }, [requestedTopic]);

  const subject = isBugReport
    ? `DigiDARA AI Powered CRM bug report: ${message.trim() || "No summary"}`
    : `DigiDARA AI Powered CRM support: ${topic}`;
  const preparedMessage = useMemo(() => {
    if (isBugReport) {
      return [
        `Bug summary: ${message.trim() || "Not provided"}`,
        "",
        "Automatic technical details",
        `Account: ${user?.name || name || "Not provided"}`,
        `Account email: ${user?.email || email || "Not provided"}`,
        `Page: ${window.location.href}`,
        `Screen size: ${window.innerWidth} x ${window.innerHeight}`,
        `Theme: ${document.documentElement.dataset.theme || "light"}`,
        `Browser: ${navigator.userAgent}`,
      ].join("\n");
    }
    return [
      `Name: ${name || "Not provided"}`,
      `Email: ${email || "Not provided"}`,
      `Help topic: ${topic}`,
      "",
      message.trim(),
    ].join("\n");
  }, [email, isBugReport, message, name, topic, user?.email, user?.name]);

  const gmailUrl = `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(SUPPORT_EMAIL)}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(preparedMessage)}`;
  const outlookUrl = `https://outlook.office.com/mail/deeplink/compose?to=${encodeURIComponent(SUPPORT_EMAIL)}&subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(preparedMessage)}`;

  const copyMessage = async () => {
    const copy = `To: ${SUPPORT_EMAIL}\nSubject: ${subject}\n\n${preparedMessage}`;
    try {
      await navigator.clipboard.writeText(copy);
    } catch {
      const textarea = document.createElement("textarea");
      textarea.value = copy;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
    }
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2200);
  };

  return <div className="page contact-support-page">
    <Link className="contact-support-back" to="/dashboard"><IconArrowLeft size={17} />Back</Link>
    <header className="contact-support-heading">
      {!isBugReport && <span className="eyebrow">DigiDARA AI Powered CRM customer care</span>}
      <h2>{isBugReport ? "Report a bug" : "Contact support"}</h2>
      <p>{isBugReport ? "Something not working? Give us the details and we'll look into it." : "Tell us what you need and our team will get back to you."}</p>
    </header>

    <Link className="contact-support-help-link" to="/help-center">
      <IconBook2 size={21} />
      <span><strong>Find an answer immediately</strong>Browse instructions for every CRM page, setup task and common problem.</span>
      <IconArrowLeft className="contact-support-help-arrow" size={18} />
    </Link>

    <form className="contact-support-form" onSubmit={(event) => event.preventDefault()}>
      {isBugReport ? <>
        <label><span>Short summary</span><input value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Briefly describe what is not working" maxLength={180} /></label>
        <p className="bug-report-context-note">Your browser, screen size, theme and account email are added automatically to help us fix it faster.</p>
      </> : <>
        <div className="contact-support-person">
          <label><span>Your name</span><input value={name} onChange={(event) => setName(event.target.value)} autoComplete="name" /></label>
          <label><span>Your email</span><input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" /></label>
        </div>
        <label><span>What do you need help with?</span><select value={topic} onChange={(event) => setTopic(event.target.value)}>{TOPICS.map((item) => <option key={item}>{item}</option>)}</select></label>
        <label><span>Message</span><textarea rows="8" value={message} onChange={(event) => setMessage(event.target.value)} placeholder="Describe what happened, what you expected, and any steps you already tried." /></label>
      </>}

      <section className="contact-support-send">
        <div><IconMail size={20} /><p>Choose how to send this to <strong>{SUPPORT_EMAIL}</strong>. Your message is filled in for you.</p></div>
        <div className="contact-support-actions">
          <a className="btn primary" href={gmailUrl} target="_blank" rel="noopener noreferrer">Send with Gmail</a>
          <a className="btn ghost" href={outlookUrl} target="_blank" rel="noopener noreferrer">Send with Outlook</a>
          <button className="btn ghost" type="button" onClick={copyMessage}>{copied ? <IconCheck size={17} /> : <IconCopy size={17} />}{copied ? "Message copied" : "Copy message"}</button>
        </div>
      </section>
    </form>
  </div>;
}
