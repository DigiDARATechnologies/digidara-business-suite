import { FiCheckCircle, FiCpu, FiSearch, FiShield } from "react-icons/fi";

const principles = [
  { icon: FiCheckCircle, title: "Verified Logic", text: "Controlled finance foundations." },
  { icon: FiSearch, title: "Explainable Insights", text: "Reasons remain visible." },
  { icon: FiShield, title: "Human Control", text: "AI suggests. You decide." },
  { icon: FiCpu, title: "Safe AI Wording", text: "Context without invented totals." },
];

export default function TrustPrinciples() {
  return (
    <section id="trust" className="dd-trust" aria-labelledby="dd-trust-title">
      <div className="dd-container">
        <header className="dd-section-heading dd-heading-row"><div><span>Trust by design</span><h2 id="dd-trust-title">Intelligence<br /><em>you can trust.</em></h2></div><p>Clarity stays connected to controlled finance logic.</p></header>
        <div className="dd-principles">{principles.map(({ icon: Icon, title, text }) => <article key={title}><Icon /><div><h3>{title}</h3><p>{text}</p></div></article>)}</div>
      </div>
    </section>
  );
}
