import { useState, useEffect, useRef, useCallback } from "react";
import { Bell, CheckCircle, Clock, Edit, CheckSquare, UserPlus, Trash2, LogOut, RefreshCw } from "lucide-react";
import { useLocation } from "wouter";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

interface Notification {
    id: string | number;
    type: string;
    message: string;
    reference_id: number;
    is_read: boolean;
    created_at: string;
    icon?: any;
    color?: string;
    title?: string;
    time?: string;
}

const CLEARED_KEY = "digidara_cleared_notifications";
const READ_KEY = "digidara_read_notifications";

const getIconForType = (type: string) => {
    switch (type) {
        case "Leave": return Edit;
        case "Resignation": return LogOut;
        case "Payroll": return Clock;
        case "Attendance": return CheckSquare;
        case "Employee": return UserPlus;
        default: return Bell;
    }
};

const getColorForType = (type: string): string => {
    switch (type) {
        case "Leave": return "text-amber-600 bg-amber-100";
        case "Resignation": return "text-red-600 bg-red-100";
        case "Payroll": return "text-emerald-600 bg-emerald-100";
        case "Attendance": return "text-orange-600 bg-orange-100";
        case "Employee": return "text-blue-600 bg-blue-100";
        default: return "text-gray-600 bg-gray-100";
    }
};

const getRelativeTime = (isoString: string): string => {
    try {
        const now = Date.now();
        const then = new Date(isoString).getTime();
        const diff = Math.floor((now - then) / 1000);
        if (diff < 60) return "Just now";
        if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
        if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
        if (diff < 86400 * 2) return "Yesterday";
        if (diff < 86400 * 7) return `${Math.floor(diff / 86400)} days ago`;
        return new Date(isoString).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });
    } catch {
        return "";
    }
};

const loadClearedIds = (): Set<string> => {
    try {
        const raw = localStorage.getItem(CLEARED_KEY);
        return raw ? new Set(JSON.parse(raw)) : new Set();
    } catch {
        return new Set();
    }
};

const saveClearedIds = (ids: Set<string>) => {
    try {
        // Only keep last 200 IDs to prevent localStorage bloat
        const arr = [...ids].slice(-200);
        localStorage.setItem(CLEARED_KEY, JSON.stringify(arr));
    } catch { }
};

const loadReadIds = (): Set<string> => {
    try {
        const raw = localStorage.getItem(READ_KEY);
        return raw ? new Set(JSON.parse(raw)) : new Set();
    } catch {
        return new Set();
    }
};

const saveReadIds = (ids: Set<string>) => {
    try {
        const arr = [...ids].slice(-500);
        localStorage.setItem(READ_KEY, JSON.stringify(arr));
    } catch { }
};

export function NotificationDropdown() {
    const [allNotifications, setAllNotifications] = useState<Notification[]>([]);
    const [readIds, setReadIds] = useState<Set<string>>(loadReadIds);
    const [clearedIds, setClearedIds] = useState<Set<string>>(loadClearedIds);
    const [isOpen, setIsOpen] = useState(false);
    const [isLoading, setIsLoading] = useState(false);
    const dropdownRef = useRef<HTMLDivElement>(null);
    const [, setLocation] = useLocation();

    // Visible notifications = those not cleared
    const notifications = allNotifications.filter(n => !clearedIds.has(String(n.id)));
    const unreadCount = notifications.filter(n => !readIds.has(String(n.id)) && !n.is_read).length;

    const fetchNotifications = useCallback(async () => {
        setIsLoading(true);
        try {
            const res = await fetchWithAuth("/api/notifications/");
            const data = await res.json();
            if (data.success && Array.isArray(data.data)) {
                const mapped: Notification[] = data.data.map((n: any) => ({
                    ...n,
                    id: String(n.id),
                    icon: getIconForType(n.type),
                    color: n.color || getColorForType(n.type),
                    time: getRelativeTime(n.created_at),
                }));
                setAllNotifications(mapped);
            }
        } catch {
            setAllNotifications([]);
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchNotifications();
        const interval = setInterval(fetchNotifications, 30000);
        const refreshOnFocus = () => fetchNotifications();
        window.addEventListener("focus", refreshOnFocus);
        return () => {
            clearInterval(interval);
            window.removeEventListener("focus", refreshOnFocus);
        };
    }, [fetchNotifications]);

    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
                setIsOpen(false);
            }
        };
        document.addEventListener("mousedown", handleClickOutside);
        return () => document.removeEventListener("mousedown", handleClickOutside);
    }, []);

    const isRead = (n: Notification) => n.is_read || readIds.has(String(n.id));

    const handleRead = (notif: Notification) => {
        setReadIds(prev => {
            const updated = new Set([...prev, String(notif.id)]);
            saveReadIds(updated);
            return updated;
        });
        setIsOpen(false);
        fetchWithAuth(`/api/notifications/${notif.id}/read`, { method: "PUT" }).catch(() => { });
        if (notif.type === "Leave") setLocation("/approvals/monitor");
        else if (notif.type === "Resignation") setLocation("/admin/resignation-management");
        else if (notif.type === "Payroll") setLocation("/payroll-run/history");
        else if (notif.type === "Attendance") setLocation("/attendance/summary");
        else if (notif.type === "Employee") setLocation("/employees/profiles");
    };

    const dismissOne = (e: React.MouseEvent, notif: Notification) => {
        e.stopPropagation(); // don't trigger handleRead
        const updated = new Set([...clearedIds, String(notif.id)]);
        setClearedIds(updated);
        saveClearedIds(updated);
    };

    const markAllAsRead = () => {
        const ids = notifications.map(n => String(n.id));
        setReadIds(prev => {
            const updated = new Set([...prev, ...ids]);
            saveReadIds(updated);
            return updated;
        });
        notifications.filter(n => !n.is_read).forEach(n => {
            fetchWithAuth(`/api/notifications/${n.id}/read`, { method: "PUT" }).catch(() => { });
        });
    };

    const clearAll = () => {
        const updated = new Set([...clearedIds, ...notifications.map(n => String(n.id))]);
        setClearedIds(updated);
        saveClearedIds(updated);
    };

    return (
        <div className="relative" ref={dropdownRef}>
            {/* Bell Button */}
            <button
                onClick={() => {
                    const nextOpen = !isOpen;
                    setIsOpen(nextOpen);
                    if (nextOpen) fetchNotifications();
                }}
                aria-label={`Admin notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
                className="h-9 w-9 rounded-xl flex items-center justify-center relative text-slate-500 hover:text-blue-600 transition-all hover:bg-slate-50 border border-slate-200/90 bg-white shadow-2xs"
            >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-rose-500 flex items-center justify-center text-[9px] font-bold text-white shadow-2xs border-2 border-white animate-pulse">
                        {unreadCount > 9 ? "9+" : unreadCount}
                    </span>
                )}
            </button>

            {isOpen && (
                <div className="absolute right-0 mt-4 w-[420px] max-w-[calc(100vw-32px)] rounded-2xl bg-surface-elevated border border-border shadow-xl z-[100] overflow-hidden flex flex-col max-h-[560px]">

                    {/* Header */}
                    <div className="px-5 py-4 border-b border-border bg-surface-secondary/40 flex justify-between items-center gap-2 shrink-0">
                        <div>
                            <h3 className="text-base font-bold text-text-primary">Notifications</h3>
                            <p className="text-xs text-text-muted mt-0.5">
                                {isLoading ? "Refreshing…" : `${unreadCount} unread · ${notifications.length} total`}
                            </p>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                            <button
                                onClick={fetchNotifications}
                                disabled={isLoading}
                                title="Refresh notifications"
                                aria-label="Refresh notifications"
                                className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-subtle text-primary transition-colors hover:bg-primary-subtle/80 disabled:opacity-50"
                            >
                                <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
                            </button>
                            {unreadCount > 0 && (
                                <button
                                    onClick={markAllAsRead}
                                    title="Mark all as read"
                                    className="whitespace-nowrap rounded-lg bg-status-success-subtle px-3 py-1.5 text-[11px] font-semibold text-status-success-fg transition-colors hover:opacity-90"
                                >
                                    Mark read
                                </button>
                            )}
                            {notifications.length > 0 && (
                                <button
                                    onClick={clearAll}
                                    title="Clear all notifications"
                                    className="text-[11px] font-semibold text-status-danger hover:opacity-90 transition-colors bg-status-danger-subtle px-3 py-1.5 rounded-lg flex items-center gap-1 whitespace-nowrap"
                                >
                                    <Trash2 className="h-3 w-3" />
                                    Clear All
                                </button>
                            )}
                        </div>
                    </div>

                    {/* Notification List */}
                    <div className="flex-1 overflow-auto custom-scrollbar">
                        {notifications.length === 0 ? (
                            <div className="p-10 text-center">
                                <CheckCircle className="h-10 w-10 text-emerald-400 mx-auto mb-3" />
                                <p className="text-sm font-semibold text-[#6B7280]">
                                    {isLoading ? "Refreshing..." : "You're all caught up!"}
                                </p>
                                <p className="text-xs text-[#9CA3AF] mt-1">
                                    {isLoading ? "Please wait..." : "No pending actions at the moment."}
                                </p>
                            </div>
                        ) : (
                            <div className="flex flex-col divide-y divide-[#F3F4F6]">
                                {notifications.map((notif) => {
                                    const read = isRead(notif);
                                    return (
                                        <div
                                            key={notif.id}
                                            className={`px-4 py-4 transition-all duration-200 hover:bg-gray-50 flex gap-4 items-center relative ${!read ? "bg-blue-50/60" : ""}`}
                                        >
                                            {/* Unread indicator */}
                                            {!read && (
                                                <div className="absolute left-0 top-0 bottom-0 w-[4px] bg-[#2563EB] rounded-r-full" />
                                            )}

                                            {/* Type Icon */}
                                            <div
                                                onClick={() => handleRead(notif)}
                                                className={`flex-shrink-0 h-10 w-10 rounded-2xl flex items-center justify-center cursor-pointer shadow-sm ${notif.color || "text-blue-600 bg-blue-100"}`}
                                            >
                                                {notif.icon && <notif.icon className="w-5 h-5" />}
                                            </div>

                                            {/* Content — clickable */}
                                            <div
                                                onClick={() => handleRead(notif)}
                                                className="flex-1 min-w-0 cursor-pointer"
                                            >
                                                <div className="flex justify-between items-start gap-2 mb-1">
                                                    <h4 className={`text-sm font-bold leading-snug ${!read ? "text-[#1F2937]" : "text-[#6B7280]"}`}>
                                                        {notif.title || notif.type}
                                                    </h4>
                                                    <span className="text-[10px] font-bold text-[#9CA3AF] whitespace-nowrap flex-shrink-0">{notif.time}</span>
                                                </div>
                                                <p className="text-xs text-[#6B7280] leading-relaxed line-clamp-2 font-medium">
                                                    {notif.message}
                                                </p>
                                            </div>

                                            {/* Dismiss button */}
                                            <button
                                                type="button"
                                                onClick={(e) => dismissOne(e, notif)}
                                                onMouseDown={(e) => e.stopPropagation()}
                                                title="Dismiss notification"
                                                aria-label={`Dismiss ${notif.title || notif.type} notification`}
                                                className="flex-shrink-0 h-9 rounded-lg border border-red-300 bg-red-50 hover:bg-red-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-500 focus-visible:ring-offset-2 flex items-center justify-center gap-1.5 px-2.5 transition-colors duration-200 shadow-sm active:scale-95 z-20"
                                                style={{ color: "#dc2626", fontSize: "12px", fontWeight: 700 }}
                                            >
                                                <span aria-hidden="true" style={{ fontSize: "18px", lineHeight: 1 }}>×</span>
                                                <span>Delete</span>
                                            </button>
                                        </div>
                                    );
                                })}
                            </div>
                        )}
                    </div>

                    {/* Footer */}
                    <div className="p-3 border-t border-border bg-surface-secondary/40 shrink-0">
                        <button
                            onClick={() => { setIsOpen(false); setLocation("/approvals/monitor"); }}
                            className="w-full bg-primary hover:bg-primary-hover text-primary-foreground text-xs font-semibold py-2.5 rounded-xl transition-all shadow-xs"
                        >
                            Review Leave Approvals
                        </button>
                    </div>
                </div>
            )}
        </div>
    );
}
