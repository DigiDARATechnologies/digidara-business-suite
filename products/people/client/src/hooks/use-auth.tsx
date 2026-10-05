import { clearSession, storeTokens, logoutSession, authenticatedFetch, onLogin, refreshSession } from "@/lib/session-client";
import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";

interface User {
    id: number;
    employee_id?: number;
    employee_number?: number;
    username: string;
    email: string;
    role: string;
    role_key?: "PLATFORM_SUPER_ADMIN" | "COMPANY_ADMIN" | "HR_ADMIN" | "EMPLOYEE";
    name?: string;
    department?: string;
    profile_picture?: string;
    has_google_identity?: boolean;
    has_people_password?: boolean;
}

interface AuthContextType {
    user: User | null;
    isLoading: boolean;
    isLoggingIn: boolean;
    login: (credentials: any, endpoint?: string) => Promise<User | void>;
    logout: () => Promise<void>;
    updateUser: (updatedUser: User) => void;
}

export const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
    const [user, setUser] = useState<User | null>(null);
    const [isLoading, setIsLoading] = useState(true);
    const [isLoggingIn, setIsLoggingIn] = useState(false);

    const updateUser = (updatedUser: User) => {
        const frontendUser = {
            ...updatedUser,
            role: (updatedUser.role && (updatedUser.role.toLowerCase() === "admin" || updatedUser.role.toLowerCase() === "administrator")) ? "Administrator" : updatedUser.role
        };
        localStorage.setItem("user", JSON.stringify(frontendUser));
        setUser(frontendUser);
    };

    useEffect(() => {
        let cancelled = false;
        const sync = () => {
            const stored = localStorage.getItem("user");
            try { setUser(stored ? JSON.parse(stored) : null); }
            catch { clearSession(); setUser(null); }
        };
        window.addEventListener("people:session-changed", sync);
        window.addEventListener("storage", sync);
        const restore = async () => {
            try {
                if (await refreshSession()) {
                    const response = await authenticatedFetch("/api/session");
                    if (!cancelled && response.ok) {
                        const data = await response.json();
                        const stored = JSON.parse(localStorage.getItem("user") || "{}");
                        updateUser({ ...stored, ...data.user });
                    }
                } else {
                    clearSession(); // Phase A sessions cannot be upgraded client-side.
                }
            } catch { /* Server validation is required before restoring identity. */ }
            finally { if (!cancelled) setIsLoading(false); }
        };
        void restore();
        return () => {
            cancelled = true;
            window.removeEventListener("people:session-changed", sync);
            window.removeEventListener("storage", sync);
        };
    }, []);

    // endpoint: /api/login (password) or /api/auth/google/exchange (one-time Google code).
    const login = async (credentials: any, endpoint: string = "/api/login") => {
        setIsLoggingIn(true);
        try {

            const res = await fetch(endpoint, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(credentials)
            });

            let data;
            try {
                // Read response once as JSON
                data = await res.json();
            } catch (err) {
                // If JSON parsing fails, log the raw response to help debug
                console.error("Login JSON parse failed. Backend might be returning non-JSON or HTML.");
                throw new Error("Invalid server response. Please check if the backend is running properly.");
            }

            if (!res.ok) {
                throw new Error(data.error || data.message || "Login failed");
            }

            const requestedPortal = credentials?.portal;
            const returnedRole = String(data.user?.role || "").trim().toLowerCase();
            const isAdminUser = returnedRole === "admin" || returnedRole === "administrator";

            if (requestedPortal === "admin" && !isAdminUser) {
                throw new Error("This account belongs to the Employee Portal. Please use Employee Login.");
            }

            if (requestedPortal === "employee" && isAdminUser) {
                throw new Error("This account belongs to the Admin Portal. Please use Admin Login.");
            }

            onLogin();
            storeTokens(data);

            const frontendUser = {
                ...data.user,
                role: (data.user.role && (data.user.role.toLowerCase() === "admin" || data.user.role.toLowerCase() === "administrator")) ? "Administrator" : data.user.role
            };

            localStorage.setItem("user", JSON.stringify(frontendUser));
            setUser(frontendUser);
            return frontendUser;
            // Redirection is handled by the Login component or ProtectedRoute 
            // once the user state is non-null.
        } catch (error: any) {
            throw error;
        } finally {
            setIsLoggingIn(false);
        }
    };

    const logout = async () => {
        await logoutSession();
        setUser(null);
        window.location.href = "/login";
    };

    return (
        <AuthContext.Provider value={{ user, isLoading, isLoggingIn, login, logout, updateUser }}>
            {children}
        </AuthContext.Provider>
    );
}
