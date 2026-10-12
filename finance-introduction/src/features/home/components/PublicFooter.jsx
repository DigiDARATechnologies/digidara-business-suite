import { Link } from "react-router-dom";
import Logo from "../../../components/common/Logo";

export default function PublicFooter({ isAuthenticated }) {
  return (
    <footer className="dd-footer">
      <div className="dd-container dd-footer-row">
        <div className="dd-footer-brand">
          <Logo size="h-9" className="rounded-xl" />
          <span>
            <strong>DigiDARA AI Finance</strong>
            <small>Finance. Intelligence. Decisions.</small>
          </span>
        </div>
        <nav aria-label="Footer navigation">
          <a href="#platform">Platform</a>
          <a href="#capabilities">Capabilities</a>
          {isAuthenticated ? (
            <Link to="/dashboard">Dashboard</Link>
          ) : (
            <>
              <Link to="/login">Login</Link>
              <Link to="/register">Sign Up</Link>
            </>
          )}
        </nav>
        <small>DigiDARA Technologies Private Limited</small>
      </div>
    </footer>
  );
}
