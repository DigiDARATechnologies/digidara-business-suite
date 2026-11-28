import { AuthenticatedImage } from "@/components/AuthenticatedImage";
import { useAuth } from "@/hooks/use-auth-hook";
import { Link, useLocation } from "wouter";
import { useEffect, useState } from "react";
import { motion } from "framer-motion";
import { NotificationDropdown } from "./NotificationDropdown";
import { ProfileDropdown } from "./ProfileDropdown";
import { ChatbotWidget } from "./ChatbotWidget";
import { BizBrand } from "./BizBrand";
import {
  Building2,
  LayoutDashboard,
  Users,
  Receipt,
  ClipboardCheck,
  LogOut,
  Bell,
  FileText,
  Settings,
  ChevronRight,
  ListChecks,
  Landmark,
  ShieldCheck,
  Sparkles,
  CalendarCheck,
  Search,
  BarChart3
} from "lucide-react";
import {
  Sidebar,
  SidebarHeader,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarMenu,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
  SidebarMenuSub,
  SidebarMenuSubItem,
} from "@/components/ui/sidebar";
import { Collapsible, CollapsibleTrigger, CollapsibleContent } from "@/components/ui/collapsible";
import { Button } from "@/components/ui/button";

export function Layout({ children }: { children: React.ReactNode }) {
  const [location] = useLocation();
  const { user, logout } = useAuth();
  const [currentTime, setCurrentTime] = useState(new Date());
  const [isChatOpen, setIsChatOpen] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 60000);
    return () => clearInterval(timer);
  }, []);

  const userRoleStr = String(user?.role_key || user?.role || "").toLowerCase();
  const isAdmin = userRoleStr === "administrator" || userRoleStr === "admin" || userRoleStr === "company_admin" || userRoleStr === "hr_admin" || userRoleStr.includes("admin");
  const isPlatformAdmin = user?.role_key === "PLATFORM_SUPER_ADMIN";

  const titleMap: Record<string, string> = {
    "/dashboard": "Executive Dashboard",
    "/employee/dashboard": "Employee Dashboard",
    "/admin/activities": "Workforce Activities",
    "/employee/activity": "My Activity Log",
    "/employees/profiles": "Employee Directory",
    "/employees/credentials": "Login Credentials",
    "/employees/recruitment": "AI Candidate Match",
    "/attendance/summary": "Attendance Summary",
    "/attendance/detailed": "Detailed Timesheets",
    "/attendance/employee": "Employee Attendance",
    "/approvals/monitor": "Leave & Requests Monitor",
    "/approvals/workflow": "Approval Workflows",
    "/employees/payments": "Payroll Management",
    "/payroll-run/history": "Salary Payout History",
    "/payroll": "Payroll Run",
    "/leave": "Leave Management",
    "/company-profile": "Company Profile",
    "/departments": "Departments & Teams",
    "/announcements": "Company Announcements",
    "/policies": "HR Policies & Handbook",
    "/plan-billing": "Subscription & Billing",
    "/settings": "System Settings",
    "/employee/profile": "My Profile",
    "/employee/attendance": "My Timesheet",
    "/employee/leave": "My Leaves & Approvals",
    "/employee/apply-leave": "Apply for Leave",
    "/employee/reports": "My Reports & Payslips",
    "/employee/resignation": "Resignation Portal",
    "/admin/resignation-management": "Resignation Requests",
    "/help-support": "Help & Support Center",
    "/platform/organizations": "Platform Organizations",
  };

  const currentPageTitle = titleMap[location] || location.substring(1).split("/").map(s => s.charAt(0).toUpperCase() + s.slice(1)).join(" › ");

  const adminMenuGroups = [
    {
      label: "Overview",
      items: [
        { title: "Dashboard", icon: LayoutDashboard, url: "/dashboard" },
        { title: "Activity Feed", icon: ListChecks, url: "/admin/activities" },
      ]
    },
    {
      label: "Workforce",
      items: [
        {
          title: "Employees",
          icon: Users,
          url: "/employees/profiles",
          subItems: [
            { title: "Employee Directory", url: "/employees/profiles" },
            { title: "Employee Credentials", url: "/employees/credentials" },
            { title: "AI Candidate Match", url: "/employees/recruitment" },
          ]
        },
        {
          title: "Attendance",
          icon: ClipboardCheck,
          url: "/attendance/summary",
          subItems: [
            { title: "Attendance Summary", url: "/attendance/summary" },
            { title: "Detailed Timesheet", url: "/attendance/detailed" },
          ]
        },
        {
          title: "Approvals",
          icon: CalendarCheck,
          url: "/approvals/monitor",
          subItems: [
            { title: "Monitor Requests", url: "/approvals/monitor" },
          ]
        },
      ]
    },
    {
      label: "Payroll & Finance",
      items: [
        {
          title: "Payroll",
          icon: Receipt,
          url: "/employees/payments",
          subItems: [
            { title: "Payroll Management", url: "/employees/payments" },
            { title: "Salary Paid History", url: "/payroll-run/history" },
          ]
        },
      ]
    },
    {
      label: "Organization",
      items: [
        { title: "Resignations", icon: LogOut, url: "/admin/resignation-management" },
        { title: "Company Profile", icon: Building2, url: "/company-profile" },
        { title: "Departments", icon: Building2, url: "/departments" },
        { title: "Announcements", icon: Bell, url: "/announcements" },
        { title: "Policies & Handbook", icon: FileText, url: "/policies" },
      ]
    },
    {
      label: "Administration",
      items: [
        { title: "Plan & Billing", icon: Receipt, url: "/plan-billing" },
        { title: "Settings", icon: Settings, url: "/settings" },
      ]
    }
  ];

  const employeeMenuGroups = [
    {
      label: "Main",
      items: [
        { title: "Dashboard", icon: LayoutDashboard, url: "/employee/dashboard" },
        { title: "Employees", icon: Users, url: "/employee/profile" },
        { title: "Attendance", icon: ClipboardCheck, url: "/employee/attendance" },
        { title: "Leave Management", icon: CalendarCheck, url: "/employee/leave" },
        { title: "Requests", icon: ListChecks, url: "/employee/activity" },
        { title: "Company Policies", icon: ShieldCheck, url: "/policies" },
        { title: "Reports", icon: BarChart3, url: "/employee/reports" },
        { title: "Settings", icon: Settings, url: "/settings" },
      ]
    }
  ];

  const platformMenuGroup = {
    label: "Platform",
    items: [
      { title: "Organizations", icon: Landmark, url: "/platform/organizations" },
    ]
  };

  const platformMenuItems = [platformMenuGroup];
  const menuItems = adminMenuGroups;
  const menuGroups = isAdmin
    ? (isPlatformAdmin ? [...platformMenuItems, ...menuItems] : menuItems)
    : employeeMenuGroups;

  const sidebarStyle = {
    "--sidebar-width": "15.25rem",
  } as React.CSSProperties;

  return (
    <SidebarProvider style={sidebarStyle} className="future-app bg-surface">
      <div className="future-app-shell flex min-h-screen w-full bg-surface text-text-primary">
        {/* Fixed Executive Dark-Navy Sidebar */}
        <Sidebar className="future-sidebar z-40 border-r border-white/10 bg-[#0F172A] text-slate-100" data-sidebar="sidebar">
          {/* Brand Logo & Title Header */}
          <SidebarHeader className="p-0 border-b border-white/10 bg-transparent shrink-0">
            <div className="flex items-center justify-between px-4 py-4">
              <Link href={isAdmin ? "/dashboard" : "/employee/dashboard"} className="flex items-center gap-2 group">
                <BizBrand onDark={true} />
              </Link>
              <span className="text-[10px] font-bold tracking-wider uppercase px-2 py-0.5 rounded-full bg-teal-500/20 text-teal-300 border border-teal-400/30 shadow-2xs">
                {isAdmin ? "Admin" : "Portal"}
              </span>
            </div>
          </SidebarHeader>

          {/* Navigation Menus with Section Headings (Scrollable) */}
          <SidebarContent className="bg-transparent text-slate-100 flex-1 px-3 py-3.5 overflow-y-auto custom-scrollbar space-y-5">
            {menuGroups.map((group) => (
              <div key={group.label} className="space-y-1">
                <p className="px-3 text-[10px] font-bold text-slate-400 uppercase tracking-widest mb-1.5">
                  {group.label}
                </p>
                <SidebarGroup className="p-0">
                  <SidebarGroupContent>
                    <SidebarMenu className="gap-1">
                      {group.items.map((item: any) => {
                        const isActive = location === item.url || (item.subItems && item.subItems.some((sub: any) => location === sub.url || location.startsWith(item.url)));

                        if (item.subItems) {
                          return (
                            <Collapsible key={item.title} asChild defaultOpen={isActive} className="group/collapsible mb-0.5">
                              <SidebarMenuItem>
                                <CollapsibleTrigger asChild>
                                  <button
                                    type="button"
                                    data-active={isActive}
                                    style={isActive ? { background: 'linear-gradient(135deg, #0D9488 0%, #0F766E 100%)', color: '#FFFFFF' } : undefined}
                                    className={`w-full flex items-center rounded-xl px-3 py-2 min-h-[38px] transition-all duration-200 text-[13px] group ${
                                      isActive
                                        ? "text-white font-semibold shadow-sm"
                                        : "text-slate-300 hover:text-white hover:bg-white/10 hover:translate-x-0.5"
                                    }`}
                                  >
                                    {item.icon && (
                                      <item.icon
                                        style={isActive ? { color: '#FFFFFF', stroke: '#FFFFFF' } : undefined}
                                        className={`h-4 w-4 mr-2.5 shrink-0 transition-transform duration-200 group-hover:scale-110 ${
                                          isActive ? "!text-white text-white" : "text-slate-400 group-hover:text-teal-300"
                                        }`}
                                      />
                                    )}
                                    <span
                                      style={isActive ? { color: '#FFFFFF' } : undefined}
                                      className="flex-1 text-left text-sm font-medium tracking-tight whitespace-nowrap overflow-hidden text-ellipsis"
                                    >
                                      {item.title}
                                    </span>
                                    <ChevronRight
                                      style={isActive ? { color: '#FFFFFF' } : undefined}
                                      className={`w-3.5 h-3.5 ml-auto transition-transform duration-200 group-data-[state=open]/collapsible:rotate-90 ${
                                        isActive ? "!text-white text-white" : "text-slate-400"
                                      }`}
                                    />
                                  </button>
                                </CollapsibleTrigger>
                                <CollapsibleContent>
                                  <SidebarMenuSub className="ml-4 border-l border-white/10 pl-2.5 my-1 space-y-1 relative">
                                    {item.subItems.map((subItem: any) => {
                                      const isSubActive = location === subItem.url;
                                      return (
                                        <SidebarMenuSubItem key={subItem.title}>
                                          <Link
                                            href={subItem.url}
                                            data-active={isSubActive}
                                            style={isSubActive ? { backgroundColor: 'rgba(20, 184, 166, 0.18)', color: '#5EEAD4' } : undefined}
                                            className={`flex items-center rounded-lg py-1.5 px-2.5 transition-all duration-150 text-[12.5px] ${
                                              isSubActive
                                                ? "text-teal-300 font-semibold bg-teal-500/15"
                                                : "text-slate-400 hover:text-white hover:bg-white/5 hover:translate-x-0.5"
                                            }`}
                                          >
                                            <span className="tracking-tight truncate">{subItem.title}</span>
                                          </Link>
                                        </SidebarMenuSubItem>
                                      );
                                    })}
                                  </SidebarMenuSub>
                                </CollapsibleContent>
                              </SidebarMenuItem>
                            </Collapsible>
                          );
                        }

                        return (
                          <SidebarMenuItem key={item.title} className="relative">
                            <Link
                              href={item.url}
                              data-active={isActive}
                              style={isActive ? { background: 'linear-gradient(135deg, #0D9488 0%, #0F766E 100%)', color: '#FFFFFF' } : undefined}
                              className={`w-full flex items-center rounded-xl px-3 py-2 min-h-[38px] transition-all duration-200 text-[13px] group relative ${
                                isActive
                                  ? "text-white font-semibold shadow-sm"
                                  : "text-slate-300 hover:text-white hover:bg-white/10 hover:translate-x-0.5"
                              }`}
                            >
                              <item.icon
                                style={isActive ? { color: '#FFFFFF', stroke: '#FFFFFF' } : undefined}
                                className={`h-4 w-4 mr-2.5 shrink-0 transition-transform duration-200 group-hover:scale-110 ${
                                  isActive ? "!text-white text-white" : "text-slate-400 group-hover:text-teal-300"
                                }`}
                              />
                              <span
                                style={isActive ? { color: '#FFFFFF' } : undefined}
                                className="flex-1 text-left text-sm font-medium tracking-tight whitespace-nowrap overflow-hidden text-ellipsis"
                              >
                                {item.title}
                              </span>
                            </Link>
                          </SidebarMenuItem>
                        );
                      })}
                    </SidebarMenu>
                  </SidebarGroupContent>
                </SidebarGroup>
              </div>
            ))}
          </SidebarContent>

          {/* Fixed Bottom Sidebar Footer */}
          <SidebarFooter className="p-0 border-t border-white/10 bg-transparent shrink-0 mt-auto">
            {/* Bottom Promotional Card */}
            <div className="p-3 mx-2.5 my-2.5 rounded-2xl bg-gradient-to-br from-teal-500/15 via-slate-800/90 to-blue-500/15 border border-white/10 text-left shadow-xs hover:border-teal-400/30 transition-colors">
              <div className="flex items-center gap-2 mb-1">
                <div className="h-6 w-6 rounded-lg bg-gradient-to-br from-teal-500 to-teal-600 text-white flex items-center justify-center shrink-0 shadow-xs">
                  <Sparkles className="h-3.5 w-3.5" />
                </div>
                <span className="text-xs font-bold text-white">Build Together</span>
              </div>
              <p className="text-[11.5px] font-medium text-slate-300 leading-snug">
                Build a Smarter Workplace Together
              </p>
              <p className="text-[10px] text-teal-300 font-semibold mt-1">
                DigiDARA People
              </p>
            </div>

            {/* User Footer Profile Card */}
            <div className="p-3 border-t border-white/10 bg-slate-950/40">
              <div className="flex items-center justify-between mb-2 px-1">
                <div className="flex items-center min-w-0 gap-2.5">
                  <div className="relative">
                    <div className="h-8 w-8 rounded-xl bg-gradient-to-br from-teal-500 to-blue-600 flex items-center justify-center text-white font-bold text-xs shrink-0 overflow-hidden shadow-xs">
                      {user?.profile_picture ? (
                        <AuthenticatedImage
                          src={`/api/employees/profile-pictures/${user.profile_picture}`}
                          alt="Profile"
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        (user?.name || user?.username || "U").charAt(0).toUpperCase()
                      )}
                    </div>
                    <span className="absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-emerald-400 ring-2 ring-[#0F172A]" />
                  </div>
                  <div className="overflow-hidden min-w-0">
                    <p className="text-xs font-semibold text-white truncate leading-tight">
                      {user?.name || user?.username || "User"}
                    </p>
                    <p className="text-[10px] text-slate-400 font-medium truncate uppercase tracking-wider">
                      {user?.role || "Employee"}
                    </p>
                  </div>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                className="w-full justify-center text-slate-300 hover:text-rose-300 hover:bg-rose-500/15 rounded-xl transition-all duration-150 font-semibold h-8 px-2 text-xs gap-1.5"
                onClick={() => logout()}
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </Button>
            </div>
          </SidebarFooter>
        </Sidebar>

        {/* Content Container */}
        <div className={`flex flex-col flex-1 min-w-0 bg-transparent relative overflow-hidden transition-[margin] duration-300 ease-out ${
          isChatOpen ? "xl:mr-[430px]" : ""
        }`}>
          {/* Executive Frosted Top Header (64px) */}
          <header className="future-app-header h-16 flex items-center justify-between px-4 sm:px-6 lg:px-8 sticky top-0 z-40">
            <div className="flex items-center gap-3">
              <SidebarTrigger className="text-text-secondary hover:text-text-primary hover:bg-surface-secondary p-2 rounded-xl transition-all border border-border hover:border-border-hover shadow-2xs" />
              <div className="h-4 w-px bg-border hidden sm:block" />

              {/* Breadcrumb Path */}
              <div className="flex items-center gap-2 text-sm">
                <span className="text-text-muted font-medium hidden lg:inline">DigiDARA</span>
                <span className="text-border hidden lg:inline">/</span>
                <span className="text-text-muted font-medium hidden md:inline">Workspace</span>
                <span className="text-border hidden md:inline">/</span>
                <h1 className="text-text-primary font-bold tracking-tight text-sm sm:text-base font-display">
                  {currentPageTitle}
                </h1>
              </div>
            </div>

            {/* Global Search Bar & Right Tools */}
            <div className="flex items-center gap-2.5 sm:gap-3">
              {/* Global search input */}
              <div className="relative hidden md:flex items-center">
                <Search className="header-search-icon absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-slate-400 pointer-events-none z-10" />
                <input
                  type="text"
                  placeholder="Search workspace..."
                  className="header-search-input h-9 w-52 lg:w-72 pl-9 pr-12 text-xs bg-slate-50 hover:bg-slate-100/70 focus:bg-white border border-slate-200/90 rounded-xl text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-primary/20 focus:border-primary transition-all shadow-2xs cursor-pointer"
                  readOnly
                  onClick={() => {}}
                />
                <kbd className="header-search-kbd absolute right-2.5 top-1/2 -translate-y-1/2 inline-flex items-center justify-center px-1.5 py-0.5 text-[10px] font-semibold text-slate-400 bg-white border border-slate-200 rounded-md shadow-2xs pointer-events-none leading-none select-none">
                  ⌘K
                </kbd>
              </div>

              {/* Live Status indicator */}
              <div className="hidden sm:flex items-center gap-2 px-3 h-9 rounded-xl bg-status-success-subtle text-status-success-fg border border-status-success/25 text-xs font-semibold shadow-2xs">
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-status-success opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-status-success" />
                </span>
                System Live
              </div>

              {isAdmin && <NotificationDropdown />}
              <div className="h-5 w-px bg-border" />
              <ProfileDropdown />
            </div>
          </header>

          {/* Main Page Canvas with Framer Motion route transition */}
          <main className="future-main flex-1 overflow-auto custom-scrollbar px-4 py-5 sm:px-6 sm:py-6 lg:px-8 relative z-10">
            <motion.div
              key={location}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
              className="future-page-enter w-full pb-28"
            >
              <div className="max-w-7xl mx-auto">
                {children}
              </div>
            </motion.div>
          </main>
        </div>
      </div>

      {/* Embedded AI Copilot */}
      <ChatbotWidget
        userRole={isAdmin ? "Admin" : "Employee"}
        userKey={user?.id || user?.username || (isAdmin ? "admin" : "employee")}
        onOpenChange={setIsChatOpen}
        compact
      />
    </SidebarProvider>
  );
}
