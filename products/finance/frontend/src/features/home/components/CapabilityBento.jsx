import { FiActivity, FiArrowRight, FiBarChart2, FiFileText, FiSearch, FiTarget } from "react-icons/fi";

export default function CapabilityBento() {
  return (
    <section id="capabilities" className="dd-capabilities" aria-labelledby="dd-capabilities-title">
      <div className="dd-container">
        <header className="dd-section-heading dd-heading-row"><div><span>Product capabilities</span><h2 id="dd-capabilities-title">Built for financial clarity.</h2></div><p>Five connected capabilities. One intelligent finance experience.</p></header>
        <div className="dd-bento">
          <article className="dd-cap-health"><header><FiActivity /><span>AI Finance Health</span></header><h3>See the bigger picture.</h3><div className="dd-health-visual" aria-hidden="true"><i /><i /><i /><span>Finance<br />intelligence</span></div></article>
          <article className="dd-cap-collections"><header><FiTarget /><span>Smart Collections</span></header><h3>Know what needs attention.</h3><div className="dd-priority-visual" aria-hidden="true"><i /><i /><i /><FiArrowRight /></div></article>
          <article className="dd-cap-expenses"><header><FiBarChart2 /><span>Expense Intelligence</span></header><h3>Understand cost pressure.</h3><div className="dd-bars-visual" aria-hidden="true"><i /><i /><i /><i /><i /></div></article>
          <article className="dd-cap-reports"><header><FiFileText /><span>AI Reports</span></header><h3>From records to management insight.</h3><div className="dd-report-visual" aria-hidden="true"><span /><span /><span /><span /></div></article>
          <article className="dd-cap-explain"><div><header><FiSearch /><span>Explainable Decisions</span></header><h3>See the reason behind the recommendation.</h3></div><div className="dd-reason-visual" aria-hidden="true"><span>Signal</span><FiArrowRight /><span>Reason</span><FiArrowRight /><strong>Action</strong></div></article>
        </div>
      </div>
    </section>
  );
}
