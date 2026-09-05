import { authenticatedFetch } from "./session-client";
/**
 * fetch-with-auth.ts
 * JSON defaults and cancellation around the shared session-aware transport.
 */

export async function fetchWithAuth(url: string, options: RequestInit = {}) {
    const headers = new Headers(options.headers || {});

    if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
        headers.set("Content-Type", "application/json");
    }
    
    const controller = new AbortController();
    const abortFromCaller = () => controller.abort();
    options.signal?.addEventListener("abort", abortFromCaller, { once: true });
    const timeoutId = setTimeout(() => controller.abort(), 15000); // 15s timeout

    try {
        const response = await authenticatedFetch(url, {
            ...options,
            headers,
            signal: controller.signal
        });
        
        clearTimeout(timeoutId);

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
