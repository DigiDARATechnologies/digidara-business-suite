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
                className="flex items-center gap-2 p-1 pl-2 pr-3 rounded-full hover:bg-gray-100 transition-colors border border-[#E5E7EB] bg-white shadow-sm"
            >
                <div className="h-7 w-7 rounded-full bg-[#2563EB] flex items-center justify-center font-bold text-white text-xs overflow-hidden">
                    {user?.profile_picture ? (
                        <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
                    ) : (
                        (user?.name || user?.username || 'AU').substring(0, 2).toUpperCase()
                    )}
                </div>
            </button>

            {isOpen && (
                <div className="absolute right-0 mt-2 w-[220px] rounded-xl bg-white border border-[#E5E7EB] shadow-xl z-50 overflow-hidden transform opacity-100 transition-all duration-200 origin-top-right">
                    <div className="p-4 border-b border-[#E5E7EB] bg-gray-50 flex items-center gap-3">
                        <div className="h-10 w-10 rounded-full bg-[#2563EB] flex items-center justify-center font-bold text-white text-lg shadow-sm overflow-hidden shrink-0">
                            {user?.profile_picture ? (
                                <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
                            ) : (
                                (user?.name || user?.username || 'AU').substring(0, 2).toUpperCase()
                            )}
                        </div>
                        <div>
                            <p className="font-bold text-[#1F2937] text-sm">{user?.name || user?.username || 'Admin User'}</p>
                            <p className="text-[#6B7280] text-xs">{user?.role || 'Administrator'}</p>
                        </div>
                    </div>

                    <div className="p-1.5 flex flex-col gap-0.5">
                        <button
                            onClick={() => handleNavigation(user?.role === "Administrator" ? "/admin/profile" : "/employee/profile")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-[#4B5563] hover:text-[#1F2937] hover:bg-gray-50 rounded-lg transition-colors text-left"
                        >
                            <User className="h-4 w-4" />
                            My Profile
                        </button>
                        <button
                            onClick={() => handleNavigation(user?.role === "Administrator" || user?.role === "Admin" ? "/dashboard" : "/employee/dashboard")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-[#4B5563] hover:text-[#1F2937] hover:bg-gray-50 rounded-lg transition-colors text-left"
                        >
                            <LayoutDashboard className="h-4 w-4" />
                            Dashboard
                        </button>
                        <button
                            onClick={() => handleNavigation("/settings")}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-[#4B5563] hover:text-[#1F2937] hover:bg-gray-50 rounded-lg transition-colors text-left"
                        >
                            <Settings className="h-4 w-4" />
                            Settings
                        </button>
                    </div>

                    <div className="p-1.5 border-t border-[#E5E7EB]">
                        <button
                            onClick={handleLogout}
                            className="w-full flex items-center gap-3 px-3 py-2 text-sm text-[#EF4444] hover:bg-[#EF4444]/5 rounded-lg transition-colors text-left font-medium"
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
