import { Link } from "react-router-dom";
import { FiArrowRight, FiLogIn, FiUserPlus, FiZap } from "react-icons/fi";

export default function FinalAction() {
  return (
    <section className="dd-final-shell" aria-labelledby="dd-final-title">
      <div className="dd-container dd-final">
        <div>
          <span>DigiDARA AI Finance</span>
          <h2 id="dd-final-title">Ready to see finance<br /><em>more clearly?</em></h2>
          <p>Turn financial activity into intelligence.</p>
          <div className="dd-final-actions">
            <Link className="dd-primary-button" to="/dashboard">Open DigiDARA AI Finance <FiArrowRight aria-hidden="true" /></Link>
            <Link className="dd-final-sign-in" to="/login"><FiLogIn aria-hidden="true" /> Login</Link>
            <Link className="dd-final-sign-in" to="/register"><FiUserPlus aria-hidden="true" /> Sign Up</Link>
          </div>
        </div>
        <div className="dd-final-flow" aria-label="Signal to insight to action"><FiZap /><div><span>Signal</span><i><b /></i><span>Insight</span><i><b /></i><strong>Action</strong></div></div>
      </div>
    </section>
  );
}
