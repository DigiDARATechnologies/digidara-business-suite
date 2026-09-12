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

export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<ApiErrorBody>;
    const body = axiosError.response?.data;
    return body?.detail || body?.error || body?.message || axiosError.message;
  }
  return error instanceof Error ? error.message : "Something went wrong";
}
