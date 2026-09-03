import React, { createContext, useContext, useState, useEffect, ReactNode } from "react";

interface User {
    id: number;
    employee_id?: number;
    username: string;
    email: string;
    role: string;
    name?: string;
    department?: string;
    profile_picture?: string;
}

interface AuthContextType {
    user: User | null;
    isLoading: boolean;
    isLoggingIn: boolean;
    login: (credentials: any) => Promise<User | void>;
    logout: () => void;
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
        const token = localStorage.getItem("jwt_token");
        const storedUser = localStorage.getItem("user");

        if (token && storedUser) {
            try {
                // Decode JWT payload safely
                const parts = token.split('.');
                if (parts.length === 3) {
                    const payload = parts[1];
                    const base64 = payload.replace(/-/g, '+').replace(/_/g, '/');
                    // Add padding if missing
                    const pad = base64.length % 4;
                    const paddedBase64 = pad ? base64 + '='.repeat(4 - pad) : base64;
                    
                    const decoded = JSON.parse(decodeURIComponent(atob(paddedBase64).split('').map(function(c) {
                        return '%' + ('00' + c.charCodeAt(0).toString(16)).slice(-2);
                    }).join('')));
                    
                    const nowSec = Math.floor(Date.now() / 1000);
                    if (decoded.exp && decoded.exp < nowSec) {
                        console.warn("Session expired");
                        localStorage.removeItem("jwt_token");
                        localStorage.removeItem("user");
                        setUser(null);
                    } else {
                        setUser(JSON.parse(storedUser));
                    }
                } else {
                    setUser(JSON.parse(storedUser));
                }
            } catch (err) {
                console.error("Auth restoration error:", err);
                // Trust stored user object as fallback if token exists
                try {
                    setUser(JSON.parse(storedUser));
                } catch {
                    localStorage.removeItem("jwt_token");
                    localStorage.removeItem("user");
                    setUser(null);
                }
            }
        }
        setIsLoading(false);
    }, []);

    const login = async (credentials: any) => {
        setIsLoggingIn(true);
        try {

            const res = await fetch("/api/login", {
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

            localStorage.setItem("jwt_token", data.token);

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

    const logout = () => {
        localStorage.removeItem("jwt_token");
        localStorage.removeItem("user");
        setUser(null);
        window.location.href = "/login";
    };

    return (
        <AuthContext.Provider value={{ user, isLoading, isLoggingIn, login, logout, updateUser }}>
            {children}
        </AuthContext.Provider>
    );
}
