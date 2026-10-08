import Link from "next/link";
import { ThemeToggle } from "../../components/ThemeToggle";

export const metadata = { title: "Terms of Service — Digidara" };

export default function TermsPage() {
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

        <h1 className="text-3xl font-black text-white">Terms of Service</h1>
        <p className="mt-2 text-sm text-slate-500">Last updated: September 15, 2026</p>

        <div className="mt-10 flex flex-col gap-8 text-sm leading-6">
          <section>
            <h2 className="mb-2 text-lg font-bold text-white">1. Agreement</h2>
            <p>
              These terms govern your use of Digidara, a product of Digidara Technologies (&quot;Digidara&quot;, &quot;we&quot;).
              By creating an account or connecting a channel, you agree to these terms.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">2. The service</h2>
            <p>
              Digidara lets you configure an AI agent, connect it to your website, WhatsApp, Instagram, and/or
              Messenger, and manage the conversations and leads it generates. You&apos;re responsible for the content
              and configuration of your own agent(s), including any knowledge base material you upload and any rules
              or system prompt you set.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">3. Your account</h2>
            <p>
              You&apos;re responsible for keeping your login credentials secure and for all activity under your account.
              You must have the right to connect any WhatsApp, Instagram, or Facebook Page/Messenger account you link
              to Digidara.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">4. Acceptable use</h2>
            <p>You agree not to use Digidara to:</p>
            <ul className="ml-5 mt-2 list-disc space-y-2">
              <li>Send unsolicited bulk messages (spam) through any connected channel</li>
              <li>Impersonate a person or business you don&apos;t represent</li>
              <li>Violate Meta&apos;s Platform Terms or the terms of any connected channel</li>
              <li>Upload unlawful, infringing, or harmful content to a knowledge base</li>
            </ul>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">5. Third-party services</h2>
            <p>
              Digidara relies on OpenAI to generate AI replies and on Meta&apos;s APIs to send/receive WhatsApp,
              Instagram, and Messenger messages. Availability of these features depends on those providers; we&apos;re
              not responsible for their outages or policy changes.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">6. Data</h2>
            <p>
              See our <Link href="/privacy" className="text-indigo-400 underline hover:text-indigo-300">Privacy Policy</Link> for
              how we handle your data and your end users&apos; conversation data, and our{" "}
              <Link href="/data-deletion" className="text-indigo-400 underline hover:text-indigo-300">Data Deletion Instructions</Link> for
              how to request deletion.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">7. Disclaimer &amp; limitation of liability</h2>
            <p>
              Digidara is provided &quot;as is.&quot; AI-generated replies may occasionally be inaccurate — you&apos;re
              responsible for reviewing your agent&apos;s configuration and knowledge base to reduce this risk. To the
              extent permitted by law, Digidara is not liable for indirect or consequential damages arising from use
              of the service.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">8. Termination</h2>
            <p>
              You may stop using Digidara and delete your account at any time. We may suspend or terminate accounts
              that violate these terms or applicable law.
            </p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">9. Governing law</h2>
            <p>These terms are governed by the laws of India.</p>
          </section>

          <section>
            <h2 className="mb-2 text-lg font-bold text-white">10. Contact</h2>
            <p>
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
