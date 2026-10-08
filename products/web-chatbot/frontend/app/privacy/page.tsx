import Link from "next/link";
import { ThemeToggle } from "../../components/ThemeToggle";

export const metadata = { title: "Privacy Policy — Digidara" };

export default function PrivacyPage() {
  return (
    <div className="tn-dark min-h-screen bg-[#080818] px-6 py-16 text-slate-300">
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center justify-between">
          <Link href="/" className="inline-flex items-center gap-2 text-sm text-slate-400 transition hover:text-white">
          <img src="/dilogo.png" alt="Digidara" className="h-6 w-6 rounded-full object-contain" />
          Digidara
        </Link>
          <ThemeToggle />
        </div>

        <h1 className="text-3xl font-black text-white">Privacy Policy</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated: September 15, 2026</p>

        <div className="mt-10 flex flex-col gap-8 text-sm leading-6">
          <section>
            <h2 className="mb-2 text-lg font-bold text-white">1. Who we are</h2>
            <p>
              Digidara (&quot;Digidara&quot;, &quot;we&quot;, &quot;us&quot;) is a product of Digidara Technologies, based in India.
              Digidara lets a business connect its website, WhatsApp, Instagram, and Facebook Messenger accounts to an
              AI assistant that answers customer questions and captures leads. This policy explains what data we
              collect, why, and how it&apos;s handled.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">2. Who this policy covers</h2>
            <p>
              This policy applies to two kinds of people: (a) business owners who sign up for a Digidara account
              (&quot;Customers&quot;), and (b) people who message a Customer&apos;s connected channel and are answered by that
              Customer&apos;s AI agent (&quot;End Users&quot;). We are a data processor on behalf of our Customers for End User
              conversation data — the Customer decides what channels to connect and what their agent is allowed to do.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">3. What we collect</h2>
            <ul className="ml-5 list-disc space-y-2">
              <li><strong className="text-white">Account data</strong> — a Customer&apos;s email, hashed password, and business name.</li>
              <li><strong className="text-white">Channel connection data</strong> — access tokens and account identifiers for WhatsApp, Instagram, and Messenger accounts a Customer chooses to connect, stored encrypted at rest.</li>
              <li><strong className="text-white">Conversation data</strong> — messages exchanged between an End User and a Customer&apos;s AI agent, on whichever channel the End User messaged, plus any name/email/phone/custom details the End User shares in that conversation.</li>
              <li><strong className="text-white">Knowledge base content</strong> — FAQ text, documents, and product/policy information a Customer uploads to power their agent&apos;s answers.</li>
              <li><strong className="text-white">Usage data</strong> — token/API usage per agent, used for billing and account limits.</li>
            </ul>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">4. How we use it</h2>
            <ul className="ml-5 list-disc space-y-2">
              <li>To generate AI replies to End User messages, grounded in the Customer&apos;s knowledge base.</li>
              <li>To capture End User contact details as a lead in the Customer&apos;s dashboard, and to classify how likely that lead is to convert (Hot/Warm/Cold), purely from the conversation content — never from data outside that conversation.</li>
              <li>To route incoming messages from Meta (WhatsApp/Instagram/Messenger webhooks) to the correct Customer and agent.</li>
              <li>To operate, secure, and improve the Digidara product.</li>
            </ul>
            <p className="mt-2">We do not sell personal data, and we do not use conversation content for advertising.</p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">5. Who we share it with</h2>
            <p>We share data only where necessary to run the service:</p>
            <ul className="ml-5 mt-2 list-disc space-y-2">
              <li><strong className="text-white">OpenAI</strong> (United States) — conversation text and knowledge base content are sent to OpenAI&apos;s API to generate AI replies and embeddings. OpenAI processes this data on our behalf and does not use it to train its models.</li>
              <li><strong className="text-white">Meta Platforms</strong> — to send/receive messages via WhatsApp, Instagram, and Messenger, using the permissions each Customer explicitly grants when they connect an account.</li>
              <li><strong className="text-white">Cloud infrastructure providers</strong> hosting our database and application servers.</li>
            </ul>
            <p className="mt-2">We do not sell or rent personal data to third parties.</p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">6. Data retention</h2>
            <p>
              We retain conversation and lead data for as long as a Customer&apos;s account is active, so their dashboard
              stays accurate. A Customer can delete individual leads or their entire account at any time; disconnecting
              a channel deletes its stored access token immediately.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">7. Security</h2>
            <p>
              Channel access tokens are encrypted at rest. Passwords are hashed, never stored in plain text. Access to
              production data is restricted to the people operating the service.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">8. Your rights</h2>
            <p>
              You can request a copy of, or the deletion of, your personal data by contacting us at the email below.
              See our <Link href="/data-deletion" className="text-indigo-400 underline hover:text-indigo-300">Data Deletion Instructions</Link> page
              for the specific process and timeline.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">9. Children&apos;s privacy</h2>
            <p>Digidara is intended for business use and is not directed at children under 16.</p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">10. Changes to this policy</h2>
            <p>We&apos;ll update the date at the top of this page if this policy changes materially.</p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">11. Contact us</h2>
            <p>
              Questions about this policy or your data:{" "}
              <a href="mailto:digidaratechnologies@gmail.com" className="text-indigo-400 underline hover:text-indigo-300">
                digidaratechnologies@gmail.com
              </a>
            </p>
          </section>
        </div>
      </div>
    </div>
  );
}
