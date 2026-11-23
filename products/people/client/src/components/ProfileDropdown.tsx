import { AuthenticatedImage } from "@/components/AuthenticatedImage";
import { useState, useRef, useEffect } from "react";
import { User, LogOut, LayoutDashboard, Settings } from "lucide-react";
import { useLocation } from "wouter";
import { useAuth } from "@/hooks/use-auth-hook";

export function ProfileDropdown() {
    const [isOpen, setIsOpen] = useState(false);
    const dropdownRef = useRef<HTMLDivElement>(null);
    const [, setLocation] = useLocation();
    const { user, logout } = useAuth();

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setIsOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => document.removeEventListener("mousedown", handleClickOutside);
    }, []);

    const handleNavigation = (path: string) => {
        setLocation(path);
        setIsOpen(false);
    };

    const handleLogout = () => {
        logout();
        setIsOpen(false);
    };

    return (
        <div className="relative" ref={dropdownRef}>
            <button
                onClick={() => setIsOpen(!isOpen)}
                className="flex items-center justify-center h-9 w-9 rounded-xl hover:bg-slate-50 transition-colors border border-slate-200/90 bg-white shadow-2xs"
            >
                <div className="h-7 w-7 rounded-lg bg-primary flex items-center justify-center font-bold text-primary-foreground text-xs overflow-hidden">
                    {user?.profile_picture ? (
                        <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
                    ) : (
                        (user?.name || user?.username || 'AU').substring(0, 2).toUpperCase()
                    )}
                </div>
            </button>

            {isOpen && (
                <div className="absolute right-0 mt-2 w-[220px] rounded-xl bg-surface-elevated border border-border shadow-lg z-50 overflow-hidden transform opacity-100 transition-all duration-200 origin-top-right">
                    <div className="p-4 border-b border-border bg-surface-secondary/50 flex items-center gap-3">
                        <div className="h-10 w-10 rounded-full bg-primary flex items-center justify-center font-bold text-primary-foreground text-base shadow-xs overflow-hidden shrink-0">
                            {user?.profile_picture ? (
                                <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
                            ) : (
                                (user?.name || user?.username || 'AU').substring(0, 2).toUpperCase()
                            )}
                        </div>
                        <div className="min-w-0">
                            <p className="font-semibold text-text-primary text-sm truncate">{user?.name || user?.username || 'Admin User'}</p>
                            <p className="text-text-muted text-xs truncate">{user?.role || 'Administrator'}</p>
                        </div>
                    </div>

                    <div className="p-1.5 flex flex-col gap-0.5">
                        <button
                            onClick={() => handleNavigation(user?.role === "Administrator" ? "/admin/profile" : "/employee/profile")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-text-secondary hover:text-text-primary hover:bg-surface-hover rounded-lg transition-colors text-left"
                        >
                            <User className="h-4 w-4 text-text-muted" />
                            My Profile
                        </button>
                        <button
                            onClick={() => handleNavigation(user?.role === "Administrator" || user?.role === "Admin" ? "/dashboard" : "/employee/dashboard")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-text-secondary hover:text-text-primary hover:bg-surface-hover rounded-lg transition-colors text-left"
                        >
                            <LayoutDashboard className="h-4 w-4 text-text-muted" />
                            Dashboard
                        </button>
                        <button
                            onClick={() => handleNavigation("/settings")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-text-secondary hover:text-text-primary hover:bg-surface-hover rounded-lg transition-colors text-left"
                        >
                            <Settings className="h-4 w-4 text-text-muted" />
                            Settings
                        </button>
                    </div>

                    <div className="p-1.5 border-t border-border">
                        <button
                            onClick={handleLogout}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-status-danger hover:bg-status-danger/10 rounded-lg transition-colors text-left font-medium"
                        >
                            <LogOut className="h-4 w-4" />
                            Sign Out
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}
