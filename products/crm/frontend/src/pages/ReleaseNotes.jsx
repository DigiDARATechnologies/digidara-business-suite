import { IconArrowLeft, IconCheck, IconNotes } from "@tabler/icons-react";
import { Link } from "react-router-dom";

const releases = [
  {
    date: "14 November 2026",
    title: "Customer clarity and reliable messaging",
    items: [
      "Customer totals now distinguish status counts from overlapping attention lists.",
      "Customer records can be edited directly from the customer list and saved to the database.",
      "WhatsApp delivery states now progress from Accepted to Delivered, Read or Failed using Meta events.",
      "AI Follow-up status filters now keep queue and history filtering separate.",
    ],
  },
  {
    date: "13 November 2026",
    title: "Lead synchronization improvements",
    items: [
      "The Leads page refreshes immediately after a successful Automation or WhatsApp synchronization.",
      "A View synced leads action opens the matching source results without stale filters.",
      "Lead phone search accepts common Indian country-code and leading-zero formats.",
    ],
  },
];

export default function ReleaseNotes() {
  return <div className="page release-notes-page">
    <Link className="contact-support-back" to="/dashboard"><IconArrowLeft size={17} />Back to dashboard</Link>
    <header className="release-notes-heading">
      <span><IconNotes size={18} />Product updates</span>
      <h1>Release Notes</h1>
      <p>See the latest improvements delivered to DigiDARA AI Powered CRM.</p>
    </header>
    <div className="release-notes-list">
      {releases.map((release) => <article key={release.date}>
        <time>{release.date}</time>
        <h2>{release.title}</h2>
        <ul>{release.items.map((item) => <li key={item}><IconCheck size={17} />{item}</li>)}</ul>
      </article>)}
    </div>
    <p className="release-notes-support">Need help with an update? <Link to="/contact-support">Contact support</Link>.</p>
  </div>;
}
