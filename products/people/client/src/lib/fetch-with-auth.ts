/**
 * fetch-with-auth.ts
 * A wrapper around fetch that automatically adds the JWT token from localStorage.
 */

export async function fetchWithAuth(url: string, options: RequestInit = {}) {
    const token = localStorage.getItem("jwt_token");
    
    const headers = new Headers(options.headers || {});
    
    if (token) {
        headers.set("Authorization", `Bearer ${token}`);
    }
    
    if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
        headers.set("Content-Type", "application/json");
    }
    
    const controller = new AbortController();
    const abortFromCaller = () => controller.abort();
    options.signal?.addEventListener("abort", abortFromCaller, { once: true });
    const timeoutId = setTimeout(() => controller.abort(), 15000); // 15s timeout

    try {
        const response = await fetch(url, {
            ...options,
            headers,
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);

        if (response.status === 401) {
            // Token expired or invalid
            localStorage.removeItem("jwt_token");
            localStorage.removeItem("user");
            // Optional: Redirect to login
            // window.location.assign("/login");
        }
        
        return response;
    } catch (error: any) {
        clearTimeout(timeoutId);
        if (error.name === 'AbortError') {
            if (options.signal?.aborted) {
                throw error;
            }
            const timeoutError = new Error("Connection failed: Server took too long to respond. Please check if the backend is running.");
            (timeoutError as any).isTimeout = true;
            throw timeoutError;
        }
        throw error;
    } finally {
        clearTimeout(timeoutId);
        options.signal?.removeEventListener("abort", abortFromCaller);
    }
}
