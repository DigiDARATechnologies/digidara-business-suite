import { AuthenticatedImage } from "@/components/AuthenticatedImage";
import { useAuth } from "@/hooks/use-auth-hook";
import { Link, useLocation } from "wouter";
import { useEffect, useState } from "react";
import { NotificationDropdown } from "./NotificationDropdown";
import { ProfileDropdown } from "./ProfileDropdown";
import { ChatbotWidget } from "./ChatbotWidget";
import {
  Building2,
  LayoutDashboard,
  Users,
  Receipt,
  ClipboardCheck,
  LogOut,
  Bell,
  Menu,
  FileText,
  CreditCard,
  Settings,
  ChevronDown,
  ListChecks,
  Plane,
  HelpCircle,
  Clock,
  User,
  LogOut as LogOutIcon,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
} from "lucide-react";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

type NavItem = {
  title: string;
  icon: any;
  url: string;
  subItems?: { title: string; url: string }[];
  section?: string;
};

export function Layout({ children }: { children: React.ReactNode }) {
  const [location, navigate] = useLocation();
  const [searchText, setSearchText] = useState("");
  const { user, logout } = useAuth();
  const [currentTime, setCurrentTime] = useState(new Date());
  const [isAdminChatOpen, setIsAdminChatOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(() => {
    try { return localStorage.getItem("sidebar-collapsed") === "1"; } catch { return false; }
  });
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 60000);
    return () => clearInterval(timer);
  }, []);

  useEffect(() => { setMobileOpen(false); }, [location]);

  const toggleCollapsed = () => {
    setCollapsed((c) => {
      try { localStorage.setItem("sidebar-collapsed", c ? "0" : "1"); } catch { /* storage unavailable */ }
      return !c;
    });
  };

  const getGreeting = () => {
    const h = currentTime.getHours();
    const name = user?.name || user?.username || "there";
    if (h >= 6 && h < 12) return `Good morning, ${name}`;
    if (h >= 12 && h < 17) return `Good afternoon, ${name}`;
    if (h >= 17 && h < 21) return `Good evening, ${name}`;
    return `Good night, ${name}`;
  };

  const isDashboard = location === "/dashboard" || location === "/employee/dashboard";
  const isAdmin = user?.role?.toLowerCase() === "administrator" || user?.role?.toLowerCase() === "admin";

  const attendanceSubItems = [
    { title: "Attendance Summary", url: "/attendance/summary" },
    { title: "Detailed Attendance", url: "/attendance/detailed" },
    { title: "Currently Present", url: "/attendance/present" },
    { title: "Out of Office", url: "/attendance/out-of-office" },
    { title: "Work From Home", url: "/attendance/wfh" },
  ];
  const employeeSubItems = [
    { title: "Employee Management", url: "/employees/profiles" },
    { title: "Employee Payments", url: "/employees/payments" },
    { title: "Employee Credentials", url: "/employees/credentials" },
  ];
  const approvalSubItems = [
    { title: "Monitor", url: "/approvals/monitor" },
    { title: "Permission Requests", url: "/approvals/work-requests" },
  ];
  const payrollRunSubItems = [
    { title: "Salary Paid History", url: "/payroll-run/history" },
    { title: "Salary Register", url: "/payroll-run/salary-register" },
  ];

  const menuItems: NavItem[] = [
    { title: "Dashboard", icon: LayoutDashboard, url: "/dashboard", section: "Main" },
    { title: "Activities", icon: ListChecks, url: "/admin/activities" },
    { title: "Employees", icon: Users, url: "/employees/profiles", subItems: employeeSubItems, section: "People" },
    { title: "Attendance", icon: ClipboardCheck, url: "/attendance/summary", subItems: attendanceSubItems },
    { title: "Approvals", icon: ListChecks, url: "/approvals/monitor", subItems: approvalSubItems },
    { title: "Resignations", icon: LogOutIcon, url: "/admin/resignation-management" },
    { title: "Payroll Run", icon: Receipt, url: "/payroll-run/history", subItems: payrollRunSubItems, section: "Payroll" },
    { title: "Razorpay Test", icon: CreditCard, url: "/razorpay-test" },
    { title: "Company Profile", icon: Building2, url: "/company-profile", section: "Company" },
    { title: "Departments", icon: Building2, url: "/departments" },
    { title: "Announcements", icon: Bell, url: "/announcements" },
    { title: "Policies", icon: FileText, url: "/policies" },
    { title: "Settings", icon: Settings, url: "/settings" },
  ];

  const employeeMenuItems: NavItem[] = [
    { title: "Dashboard", icon: LayoutDashboard, url: "/employee/dashboard", section: "Main" },
    { title: "My Profile", icon: User, url: "/employee/profile", section: "My Work" },
    { title: "My Attendance", icon: Clock, url: "/employee/attendance" },
    { title: "My Activity", icon: ListChecks, url: "/employee/activity" },
    { title: "Leave & Approvals", icon: Plane, url: "/employee/leave" },
    { title: "My Reports", icon: FileText, url: "/employee/reports" },
    { title: "Resignation", icon: LogOutIcon, url: "/employee/resignation" },
    { title: "Announcements", icon: Bell, url: "/announcements", section: "Company" },
    { title: "Policies", icon: FileText, url: "/policies" },
    { title: "Settings", icon: Settings, url: "/settings" },
    { title: "Help & Support", icon: HelpCircle, url: "/help-support" },
  ];

  const currentMenuItems = isAdmin ? menuItems : employeeMenuItems;
  const isItemActive = (item: NavItem) =>
    location === item.url ||
    (item.subItems ? item.subItems.some((s) => location === s.url || location.startsWith(s.url)) : false);
  const isGroupOpen = (item: NavItem) => openGroups[item.title] ?? isItemActive(item);
  const toggleGroup = (item: NavItem) => setOpenGroups((g) => ({ ...g, [item.title]: !isGroupOpen(item) }));
  const homeUrl = isAdmin ? "/dashboard" : "/employee/dashboard";
  const displayName = user?.name || user?.username || "User";

  const PAGE_TITLES: Record<string, string> = {
    "/dashboard": "Dashboard", "/employee/dashboard": "Dashboard", "/admin/activities": "Activities",
    "/employees/profiles": "Employee Management", "/employees/payments": "Employee Payments",
    "/employees/credentials": "Employee Credentials", "/employees/analytics": "Employee Analytics",
    "/attendance/summary": "Attendance Summary", "/attendance/detailed": "Detailed Attendance",
    "/attendance/present": "Currently Present", "/attendance/out-of-office": "Out of Office", "/attendance/wfh": "Work From Home",
    "/approvals/monitor": "Leave Approvals", "/approvals/work-requests": "Permission Requests", "/approvals/workflow": "Approval Workflow",
    "/payroll-run/history": "Salary Paid History", "/payroll-run/salary-register": "Salary Register",
    "/payroll-run/calculate-salary": "Salary Calculator", "/payroll-run/final-salary": "Final Salary",
    "/admin/resignation-management": "Resignations", "/company-profile": "Company Profile", "/departments": "Departments",
    "/announcements": "Announcements", "/policies": "Policies", "/razorpay-test": "Razorpay Test", "/settings": "Settings",
    "/employee/profile": "My Profile", "/employee/attendance": "My Attendance", "/employee/activity": "My Activity",
    "/employee/leave": "Leave & Approvals", "/employee/apply-leave": "Apply for Leave", "/employee/reports": "My Reports",
    "/employee/resignation": "Resignation", "/help-support": "Help & Support", "/notifications": "Notifications",
  };
  const pageTitle = PAGE_TITLES[location] || (currentMenuItems.find(isItemActive)?.title) || "DigiDARA People";
  const groupOf = currentMenuItems.find((i) => i.subItems?.some((sub) => sub.url === location));
  const crumbs: { label: string; href?: string }[] = [{ label: "Home", href: homeUrl }];
  if (groupOf) crumbs.push({ label: groupOf.title });
  if (location !== homeUrl) crumbs.push({ label: pageTitle });

  const submitSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchText.trim();
    if (!q) return;
    navigate(`/employees/profiles?q=${encodeURIComponent(q)}`);
    setSearchText("");
  };

  const withTip = (compact: boolean, label: string, node: React.ReactNode) =>
    compact ? (
      <Tooltip>
        <TooltipTrigger asChild>{node as any}</TooltipTrigger>
        <TooltipContent side="right" className="text-xs">{label}</TooltipContent>
      </Tooltip>
    ) : node;

  const renderNav = (compact: boolean) => (
    <nav className="app-side-nav" aria-label="Main navigation">
      {currentMenuItems.map((item) => {
        const active = isItemActive(item);
        const open = isGroupOpen(item);
        return (
          <div key={item.title}>
            {item.section && !compact && <div className="app-side-section">{item.section}</div>}
            {item.section && compact && <div className="app-side-divider" />}
            {item.subItems ? (
              <>
                {withTip(compact, item.title, (
                  <button
                    type="button"
                    className={`app-side-link ${active ? "is-active" : ""}`}
                    onClick={() => (compact ? navigate(item.url) : toggleGroup(item))}
                    aria-expanded={open}
                    aria-label={item.title}
                  >
                    <item.icon className="app-side-icon" />
                    {!compact && <span className="flex-1 text-left">{item.title}</span>}
                    {!compact && <ChevronDown className={`h-4 w-4 opacity-70 transition-transform duration-200 ${open ? "rotate-180" : ""}`} />}
                  </button>
                ))}
                {open && !compact && (
                  <div className="app-side-sub">
                    {item.subItems.map((sub) => (
                      <Link key={sub.url} href={sub.url} className={`app-side-sublink ${location === sub.url ? "is-active" : ""}`}>
                        {sub.title}
                      </Link>
                    ))}
                  </div>
                )}
              </>
            ) : (
              withTip(compact, item.title, (
                <Link href={item.url} className={`app-side-link ${active ? "is-active" : ""}`} aria-label={item.title} aria-current={active ? "page" : undefined}>
                  <item.icon className="app-side-icon" />
                  {!compact && <span className="flex-1 text-left">{item.title}</span>}
                </Link>
              ))
            )}
          </div>
        );
      })}
    </nav>
  );

  const brand = (compact: boolean) => (
    <Link href={homeUrl}>
      <div className="app-brand cursor-pointer">
        <img src="/DD logo.jpg" alt="DigiDARA Logo" className="app-brand-logo" />
        {!compact && (
          <div className="min-w-0 leading-none">
            <div className="app-brand-name">DigiDARA</div>
            <div className="app-brand-sub">People</div>
          </div>
        )}
      </div>
    </Link>
  );

  const userBlock = (compact: boolean) => (
    <div className="app-side-foot">
      <div className="app-side-user">
        <div className="app-side-avatar">
          {user?.profile_picture ? (
            <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
          ) : (
            displayName.charAt(0).toUpperCase()
          )}
        </div>
        {!compact && (
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold">{displayName}</p>
            <p className="truncate text-[10px] font-semibold uppercase tracking-widest ">{user?.role || "Employee"}</p>
          </div>
        )}
      </div>
      {withTip(compact, "Sign out", (
        <button type="button" className="app-side-link app-side-signout" onClick={() => logout()} aria-label="Sign out">
          <LogOut className="app-side-icon" />
          {!compact && <span>Sign out</span>}
        </button>
      ))}
    </div>
  );

  return (
    <>
      <TooltipProvider delayDuration={120}>
      <div className="app-shell flex min-h-screen w-full">
        {/* Left sidebar (desktop) */}
        <aside className={`app-side hidden lg:flex ${collapsed ? "is-collapsed" : ""}`}>
          <div className="app-side-head">{brand(collapsed)}</div>
          <div className="app-side-scroll custom-scrollbar">{renderNav(collapsed)}</div>
          {userBlock(collapsed)}
        </aside>

        <div
          className={`flex min-w-0 flex-1 flex-col transition-[margin] duration-300 ease-out ${
            isAdmin && isAdminChatOpen ? "xl:mr-[430px]" : ""
          }`}
        >
          <header className="app-topbar sticky top-0 z-30">
            <div className="app-topbar-inner">
              <button type="button" className="app-icon-btn hidden lg:grid" onClick={toggleCollapsed} aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}>
                {collapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
              </button>
              <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
                <SheetTrigger asChild>
                  <button type="button" className="app-icon-btn lg:hidden" aria-label="Open menu"><Menu className="h-5 w-5" /></button>
                </SheetTrigger>
                <SheetContent side="left" className="app-drawer w-[290px] p-0">
                  <div className="flex h-full flex-col">
                    <div className="app-side-head">{brand(false)}</div>
                    <div className="app-side-scroll custom-scrollbar">{renderNav(false)}</div>
                    {userBlock(false)}
                  </div>
                </SheetContent>
              </Sheet>

              <div className="app-topbar-title min-w-0">
                <nav aria-label="Breadcrumb" className="app-crumbs">
                  {crumbs.map((c, i) => (
                    <span key={c.label + i} className="flex items-center gap-1.5">
                      {i > 0 && <span className="sep">/</span>}
                      {c.href && i < crumbs.length - 1 ? <Link href={c.href}>{c.label}</Link> : <span className={i === crumbs.length - 1 ? "font-medium text-[#0F172A]" : ""}>{c.label}</span>}
                    </span>
                  ))}
                </nav>
                <h2>{isDashboard ? getGreeting() : pageTitle}</h2>
              </div>

              {isAdmin && (
                <form className="app-search ml-auto hidden md:block" onSubmit={submitSearch} role="search">
                  <Search aria-hidden="true" />
                  <input value={searchText} onChange={(e) => setSearchText(e.target.value)} placeholder="Search employees..." aria-label="Search employees" />
                </form>
              )}

              <div className={`app-tools ${isAdmin ? "" : "ml-auto"}`}>
                <NotificationDropdown isAdmin={isAdmin} />
                <ProfileDropdown />
              </div>
            </div>
          </header>

          <main className="app-main flex-1 px-4 py-6 sm:px-6 lg:px-8">
            <div className="app-page w-full">{children}</div>
          </main>
        </div>
      </div>
      </TooltipProvider>
      {isAdmin && (
        <ChatbotWidget
          userRole="Admin"
          userKey={user?.username || "admin"}
          onOpenChange={setIsAdminChatOpen}
        />
      )}
    </>
  );
}
