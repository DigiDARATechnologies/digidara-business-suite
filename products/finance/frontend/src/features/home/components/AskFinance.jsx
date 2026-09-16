import { Link } from "react-router-dom";
import { FiArrowRight, FiCheck, FiMessageCircle, FiSearch, FiUserPlus, FiZap } from "react-icons/fi";

export default function AskFinance({ isAuthenticated }) {
  const destination = isAuthenticated ? "/dashboard" : "/register";
  return (
    <section className="dd-ask" aria-labelledby="dd-ask-title">
      <div className="dd-container dd-ask-layout">
        <header className="dd-section-heading dd-dark-heading"><span>Ask DigiDARA</span><h2 id="dd-ask-title">Ask.<br />Understand.<br /><em>Act.</em></h2><p>Finance questions. Clear answers.</p></header>
        <div className="dd-chat" aria-label="Conceptual Ask DigiDARA interaction">
          <div className="dd-chat-head"><span><FiMessageCircle /> Public AI interaction</span><small><i /> Conceptual</small></div>
          <div className="dd-user-message"><small>You</small><p>What should I review first?</p></div>
          <div className="dd-ai-message"><div><FiZap /></div><article><small>DigiDARA</small><p>I&apos;ve identified the area that deserves attention and prepared the next step.</p><footer><span><FiSearch /> Reason available</span><span><FiCheck /> Action ready</span></footer></article></div>
          <Link className="dd-chat-link" to={destination}>{isAuthenticated ? <>Open AI Finance <FiArrowRight aria-hidden="true" /></> : <><FiUserPlus aria-hidden="true" /> Create Account</>}</Link>
        </div>
      </div>
    </section>
  );
}
