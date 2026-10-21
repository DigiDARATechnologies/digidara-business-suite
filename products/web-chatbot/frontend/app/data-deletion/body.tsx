import { PolicyLink } from "../../components/PolicyNav";

export function DataDeletionBody() {
  return (
    <div className="mt-10 flex flex-col gap-8 text-sm leading-6">
      <section>
        <p>
          This page explains how to request deletion of your data from Digidara, whether you&apos;re a business
          using Digidara (a &quot;Customer&quot;) or someone who messaged a business on WhatsApp, Instagram, or Messenger
          and was answered by a Digidara-powered AI agent (an &quot;End User&quot;).
        </p>
      </section>

      <section>
        <h2 className="mb-2 text-lg font-bold text-white">If you&apos;re a Customer (business account)</h2>
        <ul className="ml-5 list-disc space-y-2">
          <li>
            <strong className="text-white">Disconnect a channel</strong> — go to that channel&apos;s automation page in
            your dashboard and click Disconnect. This immediately deletes the stored access token for that
            WhatsApp/Instagram/Messenger connection from our database.
          </li>
          <li>
            <strong className="text-white">Delete a lead</strong> — remove an individual captured lead (name, email,
            phone and the chat messages) directly from your Leads page with the Delete button. A copy you already synced to your own CRM is not removed by this; delete it there too.
          </li>
          <li>
            <strong className="text-white">Delete your whole account</strong> — email{" "}
            <a href="mailto:support@digidaratechnologies.com" className="text-indigo-400 underline hover:text-indigo-300">
              support@digidaratechnologies.com
            </a>{" "}
            from your account&apos;s registered email address requesting account deletion. We permanently delete
            your account, all connected channel tokens, agents, knowledge base content, conversations, and leads
            within 30 days, except where we&apos;re required to retain limited records for legal or accounting
            reasons.
          </li>
        </ul>
      </section>

      <section>
        <h2 className="mb-2 text-lg font-bold text-white">If you&apos;re an End User (you messaged a business)</h2>
        <p>
          If you sent a message to a business that uses Digidara and want your conversation and any details you
          shared (name, email, phone) deleted, email{" "}
          <a href="mailto:support@digidaratechnologies.com" className="text-indigo-400 underline hover:text-indigo-300">
            support@digidaratechnologies.com
          </a>{" "}
          with:
        </p>
        <ul className="ml-5 mt-2 list-disc space-y-2">
          <li>The business name or account you messaged (e.g. their Instagram handle or WhatsApp number)</li>
          <li>The phone number, Instagram handle, or email you messaged from</li>
          <li>Roughly when the conversation happened</li>
        </ul>
        <p className="mt-2">
          We&apos;ll verify the request and delete the matching conversation and any captured contact details within
          30 days. Because we act as a data processor for the business you messaged, we may also notify that
          business of your request where required.
        </p>
      </section>

      <section>
        <h2 className="mb-2 text-lg font-bold text-white">What gets deleted</h2>
        <p>
          Message history, captured name/email/phone/custom fields, lead records, and any channel access tokens
          tied to the account or conversation in question. Aggregated, de-identified usage statistics that can no
          longer be linked to you are not affected.
        </p>
      </section>

      <section>
        <p className="text-slate-400">
          See our full <PolicyLink id="privacy" className="text-indigo-400 underline hover:text-indigo-300">Privacy Policy</PolicyLink> for
          more on what we collect and why.
        </p>
      </section>
    </div>
  );
}
