import { createRoot } from "react-dom/client";
import { AuthProvider } from "./hooks/use-auth";
import { ErrorBoundary } from "./components/error-boundary";
import App from "./App";
import "./index.css";
import "./styles/future-ui.css";

import { authenticatedFetch } from "./lib/session-client";

window.fetch = authenticatedFetch;

createRoot(document.getElementById("root")!).render(
    <div className="future-root">
        <ErrorBoundary>
            <AuthProvider>
                <App />
            </AuthProvider>
        </ErrorBoundary>
    </div>
);

// CI rollout proof only: intentionally invalid syntax; reverted in the next commit.
const peopleCiBrokenBuildProof = ;
