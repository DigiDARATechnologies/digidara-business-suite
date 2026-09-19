import { Link } from "react-router-dom";
import { FiArrowRight, FiCheck, FiCpu, FiLogIn, FiUserPlus, FiZap } from "react-icons/fi";

const signals = ["Invoices", "Expenses", "Collections", "Business activity"];
const stages = ["Monitor", "Analyze", "Prioritize", "Explain"];

function IntelligenceCanvas() {
  return (
    <div id="intelligence" className="dd-intelligence-canvas" aria-label="Financial signals transformed into an insight and prepared action">
      <div className="dd-canvas-top"><span><FiCpu /> Intelligence canvas</span><small><i /> Conceptual demonstration</small></div>
      <svg className="dd-signal-lines" viewBox="0 0 720 390" preserveAspectRatio="none" aria-hidden="true">
        <path id="dd-path-1" d="M112 70 C235 70 250 155 332 188" />
        <path id="dd-path-2" d="M112 150 C235 150 260 176 332 195" />
        <path id="dd-path-3" d="M112 240 C235 240 260 218 332 204" />
        <path id="dd-path-4" d="M112 320 C235 320 250 250 332 212" />
        <path id="dd-path-5" d="M428 200 C520 200 548 200 620 200" />
        {[1, 2, 3, 4].map((number, index) => <circle r="3.5" key={number}><animateMotion dur="1.2s" begin={`${index * .14}s`} fill="freeze"><mpath href={`#dd-path-${number}`} /></animateMotion></circle>)}
        <circle className="dd-output-node" r="4"><animateMotion dur=".7s" begin="1.2s" fill="freeze"><mpath href="#dd-path-5" /></animateMotion></circle>
      </svg>
      <div className="dd-signal-column"><small>Input signals</small>{signals.map((signal, index) => <span style={{ "--signal-index": index }} key={signal}><i />{signal}</span>)}</div>
      <div className="dd-core-column">
        <div className="dd-ai-core"><i /><i /><div><FiZap /><strong>DigiDARA</strong><span>AI Core</span></div></div>
        <div className="dd-core-stages">{stages.map((stage, index) => <span style={{ "--stage-index": index }} key={stage}>{stage}</span>)}</div>
      </div>
      <article className="dd-insight-panel"><small>Insight ready</small><h3>Reason identified</h3><p><FiCheck /> Recommended next action prepared</p><a href="#platform">See the process <FiArrowRight /></a></article>
      <div className="dd-canvas-flow"><span>Input signals</span><FiArrowRight /><span>AI core</span><FiArrowRight /><span>Insight</span><FiArrowRight /><strong>Action</strong></div>
    </div>
  );
}

export default function EditorialHero({ isAuthenticated }) {
  return (
    <section id="platform" className="dd-hero" aria-labelledby="dd-hero-title">
      <div className="dd-container dd-hero-layout">
        <div className="dd-hero-copy">
          <span className="dd-eyebrow"><i /> DigiDARA AI Finance</span>
          <h1 id="dd-hero-title">Finance meets <em>intelligence.</em></h1>
          <h2>See beyond numbers. <span>Decide with AI.</span></h2>
          <p>DigiDARA AI Finance connects your financial data with AI-powered intelligence to reveal risks, opportunities, and what to do next.</p>
          <div className="dd-hero-actions">
            {!isAuthenticated ? (
              <>
                <Link className="dd-primary-button" to="/register">Start for Free <FiArrowRight aria-hidden="true" /></Link>
                <Link className="dd-secondary-button" to="/login"><FiLogIn aria-hidden="true" /> Login</Link>
              </>
            ) : (
              <>
                <Link className="dd-primary-button" to="/dashboard">Go to Dashboard <FiArrowRight aria-hidden="true" /></Link>
                <a href="#capabilities" className="dd-secondary-button">Explore Platform</a>
              </>
            )}
          </div>
          <div className="dd-proof-line"><span>Verified Logic</span><i /> <span>Explainable AI</span><i /> <span>Human Controlled</span></div>
        </div>
        <IntelligenceCanvas />
      </div>
    </section>
  );
}
