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
  Settings,
  ChevronRight,
  ListChecks,
  Plane,
  HelpCircle,
  Clock,
  User,
  PanelLeftClose,
  PanelLeftOpen,
  LogOut as LogOutIcon,
  Landmark
} from "lucide-react";
import {
  Sidebar,
  SidebarContent,
  SidebarGroup,
  SidebarGroupContent,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarTrigger,
  SidebarMenuSub,
  SidebarMenuSubItem,
  SidebarMenuSubButton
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

  const getGreeting = () => {
    const h = currentTime.getHours();
    const name = user?.name || user?.username || 'there';
    if (h >= 6 && h < 12) return `Good Morning, ${name}! ☀️`;
    if (h >= 12 && h < 17) return `Good Afternoon, ${name}! 🌤️`;
    if (h >= 17 && h < 21) return `Good Evening, ${name}! 🌙`;
    return `Good Night, ${name}! 🌙`;
  };

  const isDashboard = location === '/dashboard' || location === '/employee/dashboard';

  // GLOBAL CLICK ORCHESTRATOR - DISABLED (Caused interaction bugs)
  useEffect(() => {
    /* 
    const handleGlobalClick = (e: MouseEvent) => { ... }
    window.addEventListener('mousedown', handleGlobalClick);
    return () => window.removeEventListener('mousedown', handleGlobalClick);
    */
  }, []);

  const isAdmin = user?.role?.toLowerCase() === "administrator" || user?.role?.toLowerCase() === "admin";
  const isPlatformAdmin = user?.role_key === "PLATFORM_SUPER_ADMIN";

  const attendanceSubItems = [
    { title: "Attendance Summary", url: "/attendance/summary" },
    { title: "Detailed Attendance", url: "/attendance/detailed" },
  ];

  const employeeSubItems = [
    { title: "Employee Management", url: "/employees/profiles" },
    { title: "Employee Credentials", url: "/employees/credentials" }
  ];

  const approvalSubItems = [
    { title: "Monitor", url: "/approvals/monitor" },
  ];

  const payrollRunSubItems = [
    { title: "Payroll Management", url: "/employees/payments" },
    { title: "Salary Paid History", url: "/payroll-run/history" },
  ];

  const menuItems = [
    { title: "Dashboard", icon: LayoutDashboard, url: "/dashboard" },
    { title: "Activities", icon: ListChecks, url: "/admin/activities" },
    { title: "Employees", icon: Users, url: "/employees/profiles", subItems: employeeSubItems },
    { title: "Attendance", icon: ClipboardCheck, url: "/attendance/summary", subItems: attendanceSubItems },
    { title: "Approvals", icon: ListChecks, url: "/approvals/monitor", subItems: approvalSubItems },
    { title: "Payroll Run", icon: Receipt, url: "/employees/payments", subItems: payrollRunSubItems },
    { title: "Resignations", icon: LogOutIcon, url: "/admin/resignation-management" },
    { title: "Company Profile", icon: Building2, url: "/company-profile" },
    { title: "Departments", icon: Building2, url: "/departments" },
    { title: "Announcements", icon: Bell, url: "/announcements" },
    { title: "Policies", icon: FileText, url: "/policies" },
    { title: "Plan & Billing", icon: Receipt, url: "/plan-billing" },
    { title: "Settings", icon: Settings, url: "/settings" },
  ];

  const employeeMenuItems = [
    { title: "Dashboard", icon: LayoutDashboard, url: "/employee/dashboard" },
    { title: "My Profile", icon: User, url: "/employee/profile" },
    { title: "My Attendance", icon: Clock, url: "/employee/attendance" },
    { title: "My Activity", icon: ListChecks, url: "/employee/activity" },
    { title: "Leave & Approvals", icon: Plane, url: "/employee/leave" },
    { title: "Announcements", icon: Bell, url: "/announcements" },
    { title: "Policies", icon: FileText, url: "/policies" },
    { title: "My Reports", icon: FileText, url: "/employee/reports" },
    { title: "Resignation", icon: LogOutIcon, url: "/employee/resignation" },
    { title: "Settings", icon: Settings, url: "/settings" },
    { title: "Help & Support", icon: HelpCircle, url: "/help-support" },
  ];

  const platformMenuItems = [
    { title: "Organizations", icon: Landmark, url: "/platform/organizations" },
  ];

  const currentMenuItems = isAdmin
    ? (isPlatformAdmin ? [...platformMenuItems, ...menuItems] : menuItems)
    : employeeMenuItems;

  const sidebarStyle = {
    "--sidebar-width": "18.25rem",
  } as React.CSSProperties;

  return (
    <>
    <SidebarProvider style={sidebarStyle} className="future-app bg-[var(--bg-main)]">
      <div className="future-app-shell flex min-h-screen w-full bg-[var(--bg-main)] text-[var(--text-primary)]">
        {/* Sidebar styled by index.css variables */}
        <Sidebar className="future-sidebar shadow-2xl z-40 sidebar border-none" data-sidebar="sidebar">
          <SidebarContent className="bg-transparent text-white">
            <div className="future-sidebar-brand flex items-center px-6 py-5 border-b border-white/10 sticky top-0 z-50 w-full mb-4 relative bg-[#1E3A8A]">
              <Link href={isAdmin ? "/dashboard" : "/employee/dashboard"}>
                <div className="flex items-center cursor-pointer gap-3 group">
                  <img src="/DD logo.jpg" alt="DigiDARA Logo" className="h-12 w-12 shrink-0 rounded-2xl object-contain shadow-lg ring-1 ring-white/15" />
                  <div className="min-w-0 text-left">
                    <h1 className="font-display font-black text-xl tracking-tight text-white uppercase leading-none">DigiDARA</h1>
                    <div className="flex items-center mt-1">
                      <span className="text-[11px] font-bold text-cyan-200 tracking-[0.24em] uppercase opacity-90">People</span>
                    </div>
                  </div>
                </div>
              </Link>
            </div>

            <div className="px-5 py-2">
              <p className="px-4 text-[11px] font-black text-blue-300 uppercase tracking-[0.2em] mb-6 drop-shadow-md">Enterprise Center</p>
              <SidebarGroup className="p-0">
                <SidebarGroupContent>
                  <SidebarMenu className="gap-2">
                    {currentMenuItems.map((item: any) => {
                      const isActive = location === item.url || (item.subItems && item.subItems.some((sub: any) => location === sub.url || location.startsWith(item.url)));

                      if (item.subItems) {
                        return (
                          <Collapsible key={item.title} asChild defaultOpen={isActive} className="group/collapsible mb-1">
                            <SidebarMenuItem>
                              <CollapsibleTrigger asChild>
                                <SidebarMenuButton
                                  tooltip={item.title}
                                  data-active={isActive}
                                  className={`rounded-xl px-4 py-6 transition-all duration-300 text-base ${isActive ? 'bg-white/20 text-white shadow-sm font-bold' : 'text-blue-100 hover:text-white hover:bg-white/10'}`}
                                >
                                  {item.icon && <item.icon className={`h-5 w-5 mr-3 transition-colors ${isActive ? 'text-white' : 'text-blue-300 group-hover/collapsible:text-white'}`} />}
                                  <span className="flex-1 tracking-wide">{item.title}</span>
                                  <ChevronRight className={`w-4 h-4 ml-auto transition-transform duration-300 group-data-[state=open]/collapsible:rotate-90 ${isActive ? 'text-white' : 'text-blue-300'}`} />
                                </SidebarMenuButton>
                              </CollapsibleTrigger>
                              <CollapsibleContent>
                                <SidebarMenuSub className="ml-6 border-l border-white/20 pl-3 mt-2 mb-4 space-y-2 relative">
                                  {item.subItems.map((subItem: any) => {
                                    const isSubActive = location === subItem.url;
                                    return (
                                      <SidebarMenuSubItem key={subItem.title}>
                                        <SidebarMenuSubButton asChild data-active={isSubActive} className={`rounded-lg py-2 px-3 transition-all duration-300 ${isSubActive ? 'text-white font-bold bg-white/20' : 'text-blue-200 hover:text-white hover:bg-white/10'}`}>
                                          <Link href={subItem.url}>
                                            <span className="text-sm font-medium tracking-wide">{subItem.title}</span>
                                          </Link>
                                        </SidebarMenuSubButton>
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
                        <SidebarMenuItem key={item.title}>
                          <SidebarMenuButton asChild data-active={isActive} className={`rounded-xl px-4 py-6 transition-all duration-300 text-[15px] ${isActive ? 'bg-white/20 text-white shadow-sm font-bold' : 'text-blue-100 hover:text-white hover:bg-white/10'}`}>
                            <Link href={item.url} className="flex items-center w-full">
                              <item.icon className={`h-5 w-5 mr-3 transition-colors ${isActive ? 'text-white' : 'text-blue-300 group-hover:text-white'}`} />
                              <span className="tracking-wide">{item.title}</span>
                            </Link>
                          </SidebarMenuButton>
                        </SidebarMenuItem>
                      );
                    })}
                  </SidebarMenu>
                </SidebarGroupContent>
              </SidebarGroup>
            </div>

            <div className="mt-auto p-6 border-t border-white/10 bg-transparent">
              <div className="flex items-center mb-6 px-2">
                <div className="h-12 w-12 rounded-2xl bg-white flex items-center justify-center text-[var(--primary)] shadow-lg font-bold mr-4 shrink-0 text-xl overflow-hidden">
                  {user?.profile_picture ? (
                      <AuthenticatedImage src={`/api/employees/profile-pictures/${user.profile_picture}`} alt="Profile" className="h-full w-full object-cover" />
                  ) : (
                      (user?.name || user?.username || 'U').charAt(0).toUpperCase()
                  )}
                </div>
                <div className="overflow-hidden">
                  <p className="text-sm font-bold text-white truncate">{user?.name || user?.username || 'User'}</p>
                  <p className="text-[10px] text-blue-200 uppercase tracking-widest font-black truncate mt-0.5">{user?.role || 'Employee'}</p>
                </div>
              </div>
              <Button
                variant="ghost"
                className="w-full justify-start text-red-200 hover:text-white hover:bg-red-500/80 rounded-xl transition-all duration-300 font-bold h-12 px-4 border border-transparent"
                onClick={() => logout()}
              >
                <LogOut className="h-5 w-5 mr-3" />
                Sign Out Platform
              </Button>
            </div>
          </SidebarContent>
        </Sidebar>

        <div className={`flex flex-col flex-1 min-w-0 bg-[var(--bg-main)] relative overflow-hidden transition-[margin] duration-300 ease-out ${
          isChatOpen ? "xl:mr-[430px]" : ""
        }`}>
          {/* Main App Header */}
          <header className="future-app-header h-[72px] flex items-center justify-between px-4 sm:px-6 lg:px-8 bg-white/80 backdrop-blur-xl border-b border-[var(--border)] sticky top-0 z-40 shadow-sm">
            <div className="flex items-center gap-6">
              <SidebarTrigger className={`text-[var(--text-secondary)] hover:text-[var(--primary)] hover:bg-[var(--primary)]/10 p-2.5 rounded-2xl transition-all duration-300 border border-[var(--border)]`} />
              <div className="future-app-context-divider h-8 w-px bg-[var(--border)] hidden md:block"></div>
              <h2 className="future-app-context text-2xl font-black font-display tracking-tight text-[var(--heading)] capitalize hidden sm:block">
                {isDashboard ? getGreeting() : (() => {
                  const titleMap: Record<string, string> = {
                    '/dashboard': 'Dashboard',
                    '/employee/dashboard': 'Dashboard',
                    '/admin/activities': 'Activity Log',
                    '/employee/activity': 'My Activity',
                    '/employees/profiles': 'Employee Management',
                    '/employees/payments': 'Employee Payments',
                    '/employees/credentials': 'Employee Credentials',
                    '/attendance/detailed': 'Detailed Attendance',
                    '/approvals/monitor': 'Leave Approvals',
                    '/payroll-run/history': 'Payroll History',
                    '/company-profile': 'Company Profile',
                    '/settings': 'Settings',
                    '/employee/profile': 'My Profile',
                    '/employee/attendance': 'My Attendance',
                    '/employee/leave': 'Leave & Approvals',
                    '/announcements': 'Announcements',
                    '/policies': 'Company Policies',
                    '/employee/apply-leave': 'Apply for Leave',
                    '/employee/reports': 'My Reports',
                    '/help-support': 'Help & Support',
                    '/platform/organizations': 'Platform Organizations',
                    '/notifications': 'Notifications',
                  };
                  return titleMap[location] || location.substring(1).replace(/-/g, ' ').replace(/\//g, ' › ');
                })()}
              </h2>
            </div>
            <div className="flex items-center gap-6">
              {isAdmin && <NotificationDropdown />}
              <div className="h-8 w-px bg-[var(--border)]"></div>
              <ProfileDropdown />
            </div>
          </header>

          <main className="future-main flex-1 overflow-auto custom-scrollbar px-4 py-5 sm:px-6 sm:py-7 lg:px-8 relative z-10 bg-transparent">
            <div className="future-page-enter w-full pb-28">
              {children}
            </div>
          </main>
        </div>
      </div>
    </SidebarProvider>
      <ChatbotWidget
        userRole={isAdmin ? "Admin" : "Employee"}
        userKey={user?.id || user?.username || (isAdmin ? "admin" : "employee")}
        onOpenChange={setIsChatOpen}
        compact
      />
    </>
  );
}
