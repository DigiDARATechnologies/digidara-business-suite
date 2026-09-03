import { createRoot } from "react-dom/client";
import { AuthProvider } from "./hooks/use-auth";
import { ErrorBoundary } from "./components/error-boundary";
import App from "./App";
import "./index.css";
import "./styles/future-ui.css";

// ─── Global Fetch Interceptor ──────────────────────────────────────────────────
// Automatically adds the JWT Authorization header to all /api/* requests.
// This means NO individual page needs to manually add the token.
const _originalFetch = window.fetch.bind(window);

window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;

    // Only inject auth header for API calls
    if (typeof url === "string" && url.startsWith("/api/")) {
        const token = localStorage.getItem("jwt_token");
        if (token) {
            const headers = new Headers(init?.headers || {});
            // Only add if not already explicitly set
            if (!headers.has("Authorization")) {
                headers.set("Authorization", `Bearer ${token}`);
            }
            init = { ...(init || {}), headers };
        }
    }

    const response = await _originalFetch(input, init);

    // Global session expiry handler: if any API call returns 401, log out
    if (response.status === 401 && typeof url === "string" && url.startsWith("/api/")) {
        // Clone to allow re-reading body
        const cloned = response.clone();
        try {
            const data = await cloned.json();
            if (data?.code === "TOKEN_EXPIRED" || data?.code === "INVALID_TOKEN" || data?.code === "NO_TOKEN") {
                localStorage.removeItem("jwt_token");
                localStorage.removeItem("user");
                // Only redirect if not already on login/signup page
                if (!window.location.pathname.includes("/login") && !window.location.pathname.includes("/signup")) {
                    window.location.href = "/login";
                }
            }
        } catch {
            // Non-JSON 401 — ignore
        }
    }

    return response;
};

createRoot(document.getElementById("root")!).render(
    <div className="future-root">
        <ErrorBoundary>
            <AuthProvider>
                <App />
            </AuthProvider>
        </ErrorBoundary>
    </div>
);
