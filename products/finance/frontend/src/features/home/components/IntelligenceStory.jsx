import { FiActivity, FiArrowRight, FiLayers, FiSearch, FiTarget } from "react-icons/fi";

const steps = [
  { number: "01", title: "Capture", text: "Finance activity enters.", icon: FiActivity },
  { number: "02", title: "Connect", text: "Signals are combined.", icon: FiLayers },
  { number: "03", title: "Understand", text: "What matters is identified.", icon: FiSearch },
  { number: "04", title: "Act", text: "The next move becomes clear.", icon: FiTarget },
];

export default function IntelligenceStory() {
  return (
    <section id="how-it-works" className="dd-story" aria-labelledby="dd-story-title">
      <div className="dd-container">
        <header className="dd-section-heading"><span>Intelligence story</span><h2 id="dd-story-title">From activity<br /><em>to intelligence.</em></h2></header>
        <ol className="dd-story-track">{steps.map(({ number, title, text, icon: Icon }, index) => <li style={{ "--story-index": index }} key={title}><div><b>{number}</b><Icon /></div><h3>{title}</h3><p>{text}</p>{index < steps.length - 1 && <FiArrowRight aria-hidden="true" />}</li>)}</ol>
      </div>
    </section>
  );
}
