import axios, { AxiosError } from "axios";
import type { ApiErrorBody } from "../types";

export const API_BASE_STORAGE_KEY = "digidara-api-base-url";

export function getApiBaseUrl(): string {
  return (
    localStorage.getItem(API_BASE_STORAGE_KEY) ||
    import.meta.env.VITE_API_BASE_URL ||
    "http://localhost:8000"
  ).replace(/\/$/, "");
}

export const api = axios.create({
  baseURL: getApiBaseUrl(),
  headers: {
    "Content-Type": "application/json"
  }
});

api.interceptors.request.use((config) => {
  config.baseURL = getApiBaseUrl();
  const token = localStorage.getItem("digidara-token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// An expired/invalid session (only the backend's own two session messages --
// a Google Calendar 401, for example, must not sign anyone out) clears the
// stored login and returns to /login, which now skips the form when a valid
// session exists (see pages/Login.tsx).
const SESSION_ERRORS = new Set(["Sign in to continue", "Session is invalid or expired"]);
api.interceptors.response.use(undefined, (error) => {
  const detail = axios.isAxiosError(error) ? (error.response?.data as ApiErrorBody | undefined)?.detail : undefined;
  if (axios.isAxiosError(error) && error.response?.status === 401 && typeof detail === "string" && SESSION_ERRORS.has(detail)) {
    localStorage.removeItem("digidara-token");
    localStorage.removeItem("digidara-user");
    if (!window.location.pathname.startsWith("/login")) window.location.assign("/login");
  }
  return Promise.reject(error);
});

export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiErrorBody>;
    const body = axiosError.response?.data;
    const detail = body?.detail;
    // FastAPI/Pydantic validation failures use an array of error objects for
    // `detail`. Passing that array to react-hot-toast makes React attempt to
    // render an object and can unmount the application instead of showing the
    // validation message.
    if (Array.isArray(detail)) {
      const messages = detail
        .map((item) => {
          if (typeof item === "string") return item;
          if (item && typeof item === "object" && "msg" in item && typeof item.msg === "string") {
            return item.msg;
          }
          return null;
        })
        .filter((message): message is string => Boolean(message));
      if (messages.length) return messages.join(". ");
      return "Please correct the highlighted fields and try again.";
    }
    if (typeof detail === "string") return detail;
    if (body?.error || body?.message) return (body.error || body.message) as string;
    if (!axiosError.response) return "Can't reach DigiDARA right now. Check your internet connection and try again.";
    if (axiosError.response.status >= 500) return "Something went wrong on our side. Please try again in a moment; if it keeps happening, contact DigiDARA support.";
    return axiosError.message;
  }
  return error instanceof Error ? error.message : "Something went wrong";
}
