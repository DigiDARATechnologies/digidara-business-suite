import { Link } from "react-router-dom";
import { minutesLeft, useUsage } from "../api/billing";

/** Shown on every page once the month's AI call minutes (plan + packs) are used up. */
export function MinutesExhaustedBanner() {
  const usage = useUsage();
  if (minutesLeft(usage.data) !== 0) return null;
  return (
    <div className="minutes-banner" role="alert">
      <span>
        <b>You've used all your AI call minutes for this month.</b> Calls are paused until you add minutes.
      </span>
      <span className="minutes-banner-actions">
        <Link to="/billing" className="btn btn-primary">Buy extra minutes</Link>
        <Link to="/billing" className="btn btn-secondary">Upgrade plan</Link>
      </span>
    </div>
  );
}
