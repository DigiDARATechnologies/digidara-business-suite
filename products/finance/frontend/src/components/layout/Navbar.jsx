import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { FiBell, FiChevronDown, FiMenu, FiPlus, FiSearch, FiSettings } from "react-icons/fi";
import { useAuth } from "../../context/AuthContext";
import { getNotifications, getUnreadCount, markAllNotificationsRead, markNotificationRead } from "../../features/notifications/services/notificationService";

export default function Navbar({ onMenuOpen }) {
  const { user, logout } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const location = useLocation();
  const navigate = useNavigate();
  const [profileOpen, setProfileOpen] = useState(false);
  const [notificationsOpen, setNotificationsOpen] = useState(false);
  const [notifications, setNotifications] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const notificationsRef = useRef(null);
  const refreshUnread = useCallback(() => getUnreadCount().then(({ count }) => setUnreadCount(count)).catch(() => {}), []);
  useEffect(() => { refreshUnread(); const timer = window.setInterval(refreshUnread, 60000); return () => window.clearInterval(timer); }, [refreshUnread]);
  useEffect(() => {
    if (!notificationsOpen) return undefined;
    const closeOnOutsideClick = (event) => { if (notificationsRef.current && !notificationsRef.current.contains(event.target)) setNotificationsOpen(false); };
    const closeOnEscape = (event) => { if (event.key === 'Escape') setNotificationsOpen(false); };
    document.addEventListener('pointerdown', closeOnOutsideClick);
    document.addEventListener('keydown', closeOnEscape);
    return () => { document.removeEventListener('pointerdown', closeOnOutsideClick); document.removeEventListener('keydown', closeOnEscape); };
  }, [notificationsOpen]);
  const openNotifications = async () => { const next = !notificationsOpen; setNotificationsOpen(next); setProfileOpen(false); if (next) { try { const data = await getNotifications(); setNotifications((data.notifications || []).filter((notification) => studentsModuleEnabled || notification.entityType !== 'Student')); } catch { setNotifications([]); } } };
  const readOne = async (notification) => { if (!notification.isRead) { await markNotificationRead(notification.id); setNotifications((rows) => rows.map((row) => row.id === notification.id ? { ...row, isRead: true } : row)); setUnreadCount((count) => Math.max(0, count - 1)); } if (notification.entityId && ['Invoice', 'Subscription', ...(studentsModuleEnabled ? ['Student'] : [])].includes(notification.entityType)) { setNotificationsOpen(false); navigate(notification.entityType === 'Invoice' ? `/invoice/${notification.entityId}` : notification.entityType === 'Subscription' ? `/subscriptions/${notification.entityId}` : '/student-finance'); } };
  const readAll = async () => { await markAllNotificationsRead(); setNotifications((rows) => rows.map((row) => ({ ...row, isRead: true }))); setUnreadCount(0); };
  const handleLogout = () => { logout(); navigate("/login"); };
  const openCommandPalette = () => window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }));
  const showNewInvoiceButton = location.pathname === "/invoice";

  return (
    <header className="sticky top-0 z-[70] border-b border-[#D9DCE6] bg-[#F7F8FC]/96 px-4 py-3 backdrop-blur-xl sm:px-6 lg:px-8">
      <div className="mx-auto flex max-w-[1680px] items-center gap-3">
        <button type="button" className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-[#D4D7E1] bg-white text-[#2B174D] shadow-sm lg:hidden" onClick={onMenuOpen} aria-label="Open navigation"><FiMenu size={19} /></button>
        <button type="button" onClick={openCommandPalette} className="flex h-10 min-w-0 flex-1 items-center gap-2 rounded-xl border border-[#D4D7E1] bg-white px-3 text-left text-sm text-[#5D6270] shadow-[0_2px_8px_rgba(24,24,37,.04)] transition hover:border-[#A99AF0] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6D4AFF]/35 sm:max-w-md" aria-label="Open search and command palette"><FiSearch className="shrink-0 text-[#5B3FE6]" /><span className="truncate">Search or run a command</span><kbd className="ml-auto hidden rounded-md bg-[#F0F1F6] px-2 py-1 text-[10px] font-bold text-[#5D6270] sm:block">Ctrl K</kbd></button>
        <div className="ml-auto flex items-center gap-2">
          {showNewInvoiceButton && <button type="button" onClick={() => navigate("/invoice/create")} className="hidden h-10 items-center gap-2 rounded-xl bg-[#6D4AFF] px-4 text-sm font-bold text-white shadow-[0_5px_14px_rgba(109,74,255,.25)] transition hover:bg-[#5B3FE6] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#6D4AFF]/40 focus-visible:ring-offset-2 sm:inline-flex"><FiPlus /> New Invoice</button>}
          <div ref={notificationsRef} className="relative"><button type="button" onClick={openNotifications} aria-label="Open notifications" aria-expanded={notificationsOpen} className="relative grid h-10 w-10 place-items-center rounded-xl border border-[#D4D7E1] bg-white text-[#5D6270] shadow-sm hover:border-[#A99AF0] hover:text-[#5B3FE6]"><FiBell />{unreadCount > 0 && <span className="absolute -right-1 -top-1 min-w-5 rounded-full bg-rose-600 px-1 text-[10px] font-black leading-5 text-white">{unreadCount > 99 ? '99+' : unreadCount}</span>}</button>
          {notificationsOpen && <div className="absolute right-0 top-12 z-[95] w-[min(24rem,calc(100vw-2rem))] overflow-hidden rounded-2xl border border-[#DDD7E8] bg-white shadow-xl"><div className="flex items-center justify-between border-b px-4 py-3"><p className="font-black">Notifications</p><button type="button" onClick={readAll} className="text-xs font-bold text-[#5B3FE6]">Mark all read</button></div><div className="max-h-96 overflow-y-auto">{notifications.length ? notifications.map((notification) => <button type="button" key={notification.id} onClick={() => readOne(notification)} className={`block w-full border-b px-4 py-3 text-left hover:bg-[#F7F5FF] ${notification.isRead ? 'bg-white' : 'bg-[#F3F0FF]'}`}><p className="text-sm font-bold text-slate-900">{notification.title}</p><p className="mt-1 text-xs leading-relaxed text-slate-600">{notification.message}</p><p className="mt-1 text-[10px] text-slate-400">{new Date(notification.createdAt).toLocaleString('en-IN')}</p></button>) : <p className="p-6 text-center text-sm text-slate-500">No notifications yet.</p>}</div></div>}</div>
          <div className="relative">
            <button type="button" onClick={() => setProfileOpen(!profileOpen)} aria-expanded={profileOpen} aria-haspopup="menu" className="flex h-10 items-center gap-2 rounded-xl border border-[#D4D7E1] bg-white px-2 text-[#171725] shadow-sm">
              <span className="grid h-8 w-8 place-items-center rounded-lg bg-[#EBE7FF] text-xs font-bold text-[#4B30BD]">{user?.username?.charAt(0).toUpperCase() || "U"}</span><span className="hidden max-w-[130px] truncate text-sm font-semibold md:block">{user?.username || "User"}</span><FiChevronDown className="text-[#5D6270]" size={14} />
            </button>
            {profileOpen && <div className="absolute right-0 top-12 z-[90] w-64 rounded-2xl border border-[#DDD7E8] bg-white p-2 shadow-[0_20px_55px_-24px_rgba(30,28,37,.35)]" role="menu">
              <div className="border-b border-[#EEEAF3] px-3 py-3"><p className="truncate text-sm font-bold text-[#1E1C25]">{user?.username || "User"}</p><p className="truncate text-xs text-[#686372]">{user?.email || "Signed in"}</p></div>
              <Link to="/settings" className="mt-1 flex min-h-10 items-center gap-2 rounded-xl px-3 text-sm font-semibold text-[#686372] hover:bg-[#F0EDF6] hover:text-[#1E1C25]"><FiSettings /> Settings</Link>
              <button type="button" onClick={handleLogout} className="mt-1 min-h-10 w-full rounded-xl px-3 text-left text-sm font-bold text-[#C85667] hover:bg-rose-50">Sign out</button>
            </div>}
          </div>
        </div>
      </div>
    </header>
  );
}
