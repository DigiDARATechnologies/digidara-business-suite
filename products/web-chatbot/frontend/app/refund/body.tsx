import { Bullets, MailLink, Section } from "../../components/LegalShell";

export function RefundBody() {
  return (
    <div className="flex flex-col gap-9">
      <Section title="1. Free trial">
        <p>Every new account gets free trial credits with no credit card. Trial credits have no cash value and cannot be refunded or transferred.</p>
      </Section>
      <Section title="2. Monthly plans">
        <Bullets items={[
          "Plan tokens reset every calendar month. Unused plan tokens do not roll over.",
          "You can cancel a plan at any time from Billing & usage. Cancelling stops future renewals; your plan stays active until the end of the period you have paid for.",
          "We do not refund a plan period that has already started, or tokens that were used or left unused during it.",
        ]} />
      </Section>
      <Section title="3. One-time token packs">
        <Bullets items={[
          "Token packs never expire and are added to your balance right after payment.",
          "Packs are non-refundable once any tokens from the pack have been used.",
          "If you have not used any tokens from a pack, you can ask for a refund within 7 days of purchase.",
        ]} />
      </Section>
      <Section title="4. When we will refund">
        <Bullets items={[
          "You were charged twice for the same purchase, or charged but your plan or tokens were not applied.",
          "A technical fault on our side stopped the service from working for an extended period.",
          "A refund is required by law.",
        ]} />
      </Section>
      <Section title="5. How to ask">
        <p>
          Email <MailLink /> from your account email with the payment date, the amount and the Razorpay payment ID if you have it. We reply within 2 business days.
        </p>
      </Section>
      <Section title="6. How refunds are paid">
        <p>Approved refunds go back to the original payment method through Razorpay. Banks usually take 5 to 10 business days to show it.</p>
      </Section>
      <Section title="7. Third-party costs">
        <p>Meta (WhatsApp, Instagram, Messenger) may charge you directly for its own services, such as WhatsApp conversation fees. Those charges are between you and Meta, and we cannot refund them.</p>
      </Section>
    </div>
  );
}
