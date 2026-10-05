import { AuthenticatedImage } from "@/components/AuthenticatedImage";
import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Label } from "@/components/ui/label";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Switch } from "@/components/ui/switch";
import { Checkbox } from "@/components/ui/checkbox";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { format } from "date-fns";
import { 
    Upload, Bell, Shield, Lock,
    Building2, UserCircle, Menu, ChevronRight, Check, X, Sun, Moon, 
    Monitor, Activity, CheckCircle2, Settings as SettingsIcon, Globe, Clock, History,
    Eye, EyeOff
} from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { fetchAPI } from "@/services/api";
import { useAuth } from "@/hooks/use-auth-hook";
import { toast } from "sonner";
import { useRef } from "react";
import { useLocation } from "wouter";

const SectionHeader = ({ title, icon: Icon }: { title: string, icon: any }) => (
    <CardHeader className="min-w-0 bg-slate-50/50 border-b border-[#E5E7EB] p-5 sm:p-6 lg:p-8 rounded-t-3xl">
        <CardTitle className="min-w-0 text-base sm:text-lg lg:text-xl font-black text-[#1F2937] flex items-center gap-3 sm:gap-4 uppercase tracking-wider">
            <span className="shrink-0 p-2.5 sm:p-3 bg-[#2563EB]/10 rounded-xl border border-[#2563EB]/20"><Icon className="h-5 w-5 sm:h-6 sm:w-6 text-[#2563EB]" /></span>
            <span className="min-w-0 [overflow-wrap:anywhere]">{title}</span>
        </CardTitle>
    </CardHeader>
);

const Field = ({ label, children }: { label: string, children: React.ReactNode }) => (
    <div className="min-w-0 w-full space-y-1.5">
        <Label className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">{label}</Label>
        {children}
    </div>
);

const PasswordInput = ({
    value,
    onChange,
}: {
    value: string;
    onChange: (value: string) => void;
}) => {
    const [isVisible, setIsVisible] = useState(false);

    return (
        <div className="settings-password-field relative min-w-0">
            <Input
                type={isVisible ? "text" : "password"}
                placeholder="••••••••"
                className="settings-password-input h-12 w-full rounded-xl bg-slate-50"
                value={value}
                onChange={(event) => onChange(event.target.value)}
            />
            <button
                type="button"
                className="settings-password-toggle"
                onClick={() => setIsVisible((visible) => !visible)}
                aria-label={isVisible ? "Hide password" : "Show password"}
                aria-pressed={isVisible}
                title={isVisible ? "Hide password" : "Show password"}
            >
                {isVisible ? <EyeOff aria-hidden="true" /> : <Eye aria-hidden="true" />}
            </button>
        </div>
    );
};

export default function Settings() {
    const { user, isLoading, updateUser } = useAuth();
    const [, setLocation] = useLocation();
    
    // Memoize role check
    const role = user?.role?.toLowerCase();
    const isAdmin = role === "administrator" || role === "admin";
    
    // Role-specific navigation items
    const NAV_ITEMS = isAdmin ? [
        { id: "company", label: "Company Profile", icon: Building2 },
        { id: "system", label: "System Config", icon: SettingsIcon },
        { id: "security", label: "Security Settings", icon: Shield },
        { id: "appearance", label: "Appearance", icon: Sun },
    ] : [
        { id: "profile", label: "Personal Profile", icon: UserCircle },
        { id: "notifications", label: "Notifications", icon: Bell },
        { id: "security", label: "Security Settings", icon: Shield },
        { id: "appearance", label: "Appearance", icon: Moon },
    ];

    const [activeSection, setActiveSection] = useState("");

    useEffect(() => {
        if (!activeSection && NAV_ITEMS.length > 0) {
            setActiveSection(NAV_ITEMS[0].id);
        }
    }, [NAV_ITEMS, activeSection]);

    if (isLoading) {
        return (
            <Layout>
                <div className="flex items-center justify-center min-h-[60vh]">
                    <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
                </div>
            </Layout>
        );
    }
    const [isSaving, setIsSaving] = useState(false);
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
    const [currentTheme, setCurrentTheme] = useState(localStorage.getItem('theme') || 'light');
    
    // Form and Toggle state
    const [companyInfo, setCompanyInfo] = useState({
        company_name: "",
        address: "",
        contact: "",
        tax_id: "",
        support_email: "",
        shift_start: "09:00",
        shift_end: "18:00",
        auto_checkout: true,
        gps_fence: false,
        office_latitude: "",
        office_longitude: "",
        geofence_radius_meters: "100"
    });

    const [toggles, setToggles] = useState<any>({
        notify_leave_status: true,
        notify_payroll: true,
        notify_announcements: true,
        email_notifications: true,
        push_notifications: true,
        auto_attendance: true,
        manual_override: false,
    });

    const [passwords, setPasswords] = useState({
        current: "",
        new: "",
        confirm: ""
    });

    const [profileInfo, setProfileInfo] = useState({
        fullName: user?.name || user?.username || "",
        email: user?.email || "",
        department: user?.department || ""
    });

    useEffect(() => {
        setProfileInfo({
            fullName: user?.name || user?.username || "",
            email: user?.email || "",
            department: user?.department || ""
        });
    }, [user?.name, user?.username, user?.email, user?.department]);

    useEffect(() => {
        const loadSettings = async () => {
            try {
                // Fetch Company Data if Admin
                if (isAdmin) {
                    const compRes = await fetchWithAuth('/api/company/');
                    const compData = await compRes.json();
                    if (compData.success && compData.data) {
                        setCompanyInfo({
                            company_name: compData.data.company_name ?? "",
                            address: compData.data.address ?? "",
                            contact: compData.data.contact ?? "",
                            tax_id: compData.data.tax_id ?? "",
                            support_email: compData.data.support_email ?? "",
                            shift_start: compData.data.shift_start ?? "09:00",
                            shift_end: compData.data.shift_end ?? "18:00",
                            auto_checkout: compData.data.auto_checkout === undefined ? true : !!compData.data.auto_checkout,
                            gps_fence: compData.data.gps_fence === undefined ? false : !!compData.data.gps_fence,
                            office_latitude: compData.data.office_latitude == null ? "" : String(compData.data.office_latitude),
                            office_longitude: compData.data.office_longitude == null ? "" : String(compData.data.office_longitude),
                            geofence_radius_meters: compData.data.geofence_radius_meters == null ? "100" : String(compData.data.geofence_radius_meters)
                        });
                    }
                }

                // Fetch User Preferences
                const prefRes = await fetchWithAuth('/api/settings/notifications');
                const prefData = await prefRes.json();
                if (prefData.success && prefData.data) {
                    setToggles(prefData.data);
                }
            } catch (error) {
                console.error("Failed to load settings:", error);
            }
        };

        if (user) loadSettings();
    }, [user, isAdmin]);

    const handleThemeChange = (theme: string) => {
        setCurrentTheme(theme);
        localStorage.setItem('theme', theme);
        document.documentElement.classList.remove('light-aura', 'midnight');
        if (theme !== 'system') {
            document.documentElement.classList.add(theme === 'light' ? 'light-aura' : 'midnight');
        }
        toast.success(`Theme updated to ${theme}`);
    };

    const handleUpdateSecurity = async () => {
        if (!passwords.current || !passwords.new || !passwords.confirm) {
            toast.error("Please fill all password fields");
            return;
        }
        if (passwords.new !== passwords.confirm) {
            toast.error("New passwords do not match");
            return;
        }
        if (passwords.new.length < 6) {
            toast.error("Password must be at least 6 characters");
            return;
        }

        setIsSaving(true);
        try {
            // Using fetchAPI for consistent error handling and proxy-friendly URL mapping
            const result = await fetchAPI<any>('/change-password', {
                method: 'POST',
                body: JSON.stringify({
                    user_id: user?.id,
                    current_password: passwords.current,
                    new_password: passwords.new
                })
            });
            
            toast.success("Password updated successfully! 🔒");
            setPasswords({ current: "", new: "", confirm: "" });
        } catch (error: any) {
            console.error("Security update error:", error);
            // fetchAPI already extracts the error message from the response
            toast.error(error.message || "Connection error. Check console for details.");
        } finally {
            setIsSaving(false);
        }
    };

    const handleSave = async () => {
        setIsSaving(true);
        try {
            // 1. Save Company & System Config (Admins only)
            if (isAdmin) {
                const res = await fetchWithAuth('/api/company/', {
                    method: 'POST',
                    body: JSON.stringify(companyInfo)
                });
                const json = await res.json();
                if (!res.ok || !json.success) {
                    throw new Error(json.message || json.error || "Failed to save company settings.");
                }
            } else {
                if (!user?.employee_id) throw new Error("Employee profile could not be identified.");
                const employeeId = user.employee_id;

                const fullName = profileInfo.fullName.trim();
                const email = profileInfo.email.trim();
                if (!fullName) throw new Error("Full Name is required.");
                if (!email) throw new Error("Work Email is required.");

                const [firstName, ...lastNameParts] = fullName.split(/\s+/);
                const profileRes = await fetchWithAuth(`/api/employees/${employeeId}`, {
                    method: 'PUT',
                    body: JSON.stringify({
                        first_name: firstName,
                        last_name: lastNameParts.join(' '),
                        email,
                        department: profileInfo.department.trim()
                    })
                });
                const profileJson = await profileRes.json();
                if (!profileRes.ok || !profileJson.success) {
                    throw new Error(profileJson.message || "Failed to update profile details.");
                }

                updateUser({
                    ...user,
                    name: fullName,
                    email,
                    department: profileInfo.department.trim()
                });
            }

            // 2. Save Notification Preferences
            const prefRes = await fetchWithAuth('/api/settings/notifications', {
                method: 'PUT',
                body: JSON.stringify(toggles)
            });
            const prefJson = await prefRes.json();
            if (!prefRes.ok || !prefJson.success) {
                throw new Error(prefJson.message || prefJson.error || "Failed to save notification settings.");
            }

            toast.success("All settings saved successfully! ✨");
        } catch (error: any) {
            toast.error(error.message || "Failed to save settings. Please try again.");
        } finally {
            setIsSaving(false);
        }
    };

    const scrollToSection = (id: string) => {
        setActiveSection(id);
        const element = document.getElementById(`section-${id}`);
        if (element) {
            const top = element.getBoundingClientRect().top + window.scrollY - 120;
            window.scrollTo({ top, behavior: 'smooth' });
        }
        setMobileMenuOpen(false);
    };


    return (
        <Layout>
            <div className="settings-page w-full min-w-0 max-w-7xl mx-auto space-y-6 pb-20">
                {/* Header Banner */}
                <div className="min-w-0 bg-white p-5 sm:p-7 lg:p-10 rounded-3xl border border-[#E5E7EB] shadow-sm relative overflow-hidden flex flex-col sm:flex-row justify-between items-stretch sm:items-center gap-5 sm:gap-6">
                    <div className="absolute top-0 right-0 w-[600px] h-[600px] bg-[#2563EB]/5 rounded-full blur-[120px] pointer-events-none" />
                    <div className="relative min-w-0">
                        <h1 className="min-w-0 text-2xl sm:text-3xl font-black text-[#1F2937] tracking-tight flex items-center gap-3 sm:gap-4 uppercase">
                            <SettingsIcon className="h-7 w-7 sm:h-8 sm:w-8 shrink-0 text-[#2563EB]" />
                            <span className="min-w-0 [overflow-wrap:anywhere]">{isAdmin ? "Organization Settings" : "My Preferences"}</span>
                        </h1>
                        <p className="text-[#6B7280] text-[10px] sm:text-xs font-bold uppercase tracking-widest opacity-70 mt-1 [overflow-wrap:anywhere]">
                            {isAdmin ? "Current organization configuration and company profile" : "Personal identifiers and account preferences"}
                        </p>
                    </div>
                    <div className="relative flex w-full sm:w-auto flex-wrap gap-3">
                        <Button onClick={handleSave} disabled={isSaving} className="settings-apply-button min-w-0 flex-1 sm:flex-none whitespace-nowrap rounded-2xl bg-[#2563EB] text-white hover:bg-[#1D4ED8] h-12 px-5 sm:px-8 font-black text-xs uppercase tracking-widest shadow-lg transition-transform hover:scale-105">
                            {isSaving ? "Saving..." : "Apply Changes"}
                        </Button>
                        <Button variant="outline" className="settings-menu-button xl:hidden shrink-0 h-12 w-12 rounded-2xl border-[#E5E7EB]" onClick={() => setMobileMenuOpen(!mobileMenuOpen)}>
                            <Menu className="h-6 w-6" />
                        </Button>
                    </div>
                </div>

                {mobileMenuOpen && (
                    <Card className="xl:hidden min-w-0 rounded-2xl border-[#E5E7EB] p-2 shadow-sm bg-white">
                        <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 gap-2">
                            {NAV_ITEMS.map((item) => {
                                const Icon = item.icon;
                                const isActive = activeSection === item.id;
                                return (
                                    <button
                                        key={item.id}
                                        onClick={() => scrollToSection(item.id)}
                                        className={cn(
                                            "settings-mobile-nav-button min-w-0 flex items-center gap-3 w-full px-4 py-3 rounded-xl text-left text-[10px] font-black uppercase tracking-widest transition-all",
                                            isActive ? "text-[#2563EB] bg-[#2563EB]/5 border border-[#2563EB]/10" : "text-[#6B7280] bg-slate-50/60"
                                        )}
                                    >
                                        <Icon className="h-4 w-4 shrink-0" />
                                        <span className="min-w-0 [overflow-wrap:anywhere]">{item.label}</span>
                                    </button>
                                );
                            })}
                        </div>
                    </Card>
                )}

                <div className="flex min-w-0 flex-col xl:flex-row gap-6 xl:gap-8 items-start">
                    {/* Navigation Sidebar */}
                    <div className="hidden xl:block w-64 2xl:w-72 shrink-0 sticky top-[100px]">
                        <Card className="rounded-3xl border-[#E5E7EB] p-3 shadow-sm bg-white/60 backdrop-blur-md">
                            {NAV_ITEMS.map((item) => {
                                const Icon = item.icon;
                                const isActive = activeSection === item.id;
                                return (
                                    <button
                                        key={item.id}
                                        onClick={() => scrollToSection(item.id)}
                                        className={cn(
                                            "settings-nav-button min-w-0 flex items-center gap-4 w-full px-5 py-4 rounded-2xl text-left text-[10px] font-black uppercase tracking-widest transition-all group",
                                            isActive ? "text-[#2563EB] bg-[#2563EB]/5 border border-[#2563EB]/10 shadow-sm" : "text-[#6B7280] hover:text-[#1F2937] hover:bg-white"
                                        )}
                                    >
                                        <Icon className={cn("h-4 w-4 shrink-0", isActive ? "text-[#2563EB]" : "group-hover:text-[#1F2937]")} />
                                        <span className="min-w-0 [overflow-wrap:anywhere]">{item.label}</span>
                                    </button>
                                );
                            })}
                        </Card>
                    </div>

                    {/* Content Sections */}
                    <div className="min-w-0 flex-1 space-y-8 w-full">
                        {isAdmin ? (
                            <>
                                {/* ADMIN: COMPANY PROFILE */}
                                <div id="section-company" className="scroll-mt-32">
                                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                        <SectionHeader title="Company Profile" icon={Building2} />
                                        <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 space-y-6">
                                            <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-5 lg:gap-6">
                                                <Field label="Company Name">
                                                    <Input 
                                                        value={companyInfo.company_name} 
                                                        onChange={(e) => setCompanyInfo({...companyInfo, company_name: e.target.value})}
                                                        className="h-12 rounded-xl bg-slate-50 border-[#E5E7EB]" 
                                                    />
                                                </Field>
                                                <Field label="Registration Number">
                                                    <Input 
                                                        value={companyInfo.tax_id} 
                                                        onChange={(e) => setCompanyInfo({...companyInfo, tax_id: e.target.value})}
                                                        className="h-12 rounded-xl bg-slate-50 border-[#E5E7EB]" 
                                                    />
                                               </Field>
                                                <Field label="Support Email">
                                                    <Input 
                                                        value={companyInfo.support_email} 
                                                        onChange={(e) => setCompanyInfo({...companyInfo, support_email: e.target.value})}
                                                        className="h-12 rounded-xl bg-slate-50 border-[#E5E7EB]" 
                                                    />
                                                </Field>
                                                <Field label="Contact Phone">
                                                    <Input 
                                                        value={companyInfo.contact} 
                                                        onChange={(e) => setCompanyInfo({...companyInfo, contact: e.target.value})}
                                                        className="h-12 rounded-xl bg-slate-50 border-[#E5E7EB]" 
                                                    />
                                                </Field>
                                             </div>
                                             <Field label="Office Address">
                                                 <Input 
                                                     value={companyInfo.address} 
                                                     onChange={(e) => setCompanyInfo({...companyInfo, address: e.target.value})}
                                                     className="h-12 rounded-xl bg-slate-50 border-[#E5E7EB]" 
                                                 />
                                             </Field>
                                        </CardContent>
                                    </Card>
                                </div>

                                {/* ADMIN: SYSTEM CONFIG */}
                                <div id="section-system" className="scroll-mt-32">
                                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                        <SectionHeader title="System Configuration" icon={SettingsIcon} />
                                        <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 space-y-6">
                                            <div className="grid min-w-0 grid-cols-1 xl:grid-cols-2 gap-8">
                                                <div className="min-w-0 space-y-4">
                                                    <h3 className="text-xs font-black text-[#6B7280] uppercase tracking-widest border-b pb-2">Attendance Rules</h3>
                                                    <div className="flex min-w-0 items-center justify-between gap-4">
                                                        <div className="min-w-0"><p className="text-sm font-bold [overflow-wrap:anywhere]">Auto Check-out</p><p className="text-[10px] text-[#6B7280] [overflow-wrap:anywhere]">Force check-out at shift end</p></div>
                                                        <Switch 
                                                            className="shrink-0"
                                                            checked={!!companyInfo.auto_checkout} 
                                                            onCheckedChange={(val) => setCompanyInfo({...companyInfo, auto_checkout: val})}
                                                        />
                                                    </div>
                                                    <div className="flex min-w-0 items-center justify-between gap-4">
                                                        <div className="min-w-0"><p className="text-sm font-bold [overflow-wrap:anywhere]">GPS Fence</p><p className="text-[10px] text-[#6B7280] [overflow-wrap:anywhere]">Restrict check-in to office location</p></div>
                                                        <Switch 
                                                            className="shrink-0"
                                                            checked={!!companyInfo.gps_fence} 
                                                            onCheckedChange={(val) => setCompanyInfo({...companyInfo, gps_fence: val})}
                                                        />
                                                    </div>
                                                    <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 gap-4 rounded-2xl border border-[#E5E7EB] bg-slate-50/70 p-4">
                                                        <div className="sm:col-span-2">
                                                            <p className="text-sm font-bold text-[#1F2937]">Primary office geofence</p>
                                                            <p className="text-[10px] text-[#6B7280]">Configure this organization’s own office coordinates. Employees must be within the allowed radius for office check-in and check-out.</p>
                                                        </div>
                                                        <Field label="Office Latitude">
                                                            <Input
                                                                type="number"
                                                                min="-90"
                                                                max="90"
                                                                step="0.0000001"
                                                                placeholder="Enter office latitude"
                                                                value={companyInfo.office_latitude}
                                                                onChange={(e) => setCompanyInfo({...companyInfo, office_latitude: e.target.value})}
                                                                className="h-12 rounded-xl bg-white"
                                                            />
                                                        </Field>
                                                        <Field label="Office Longitude">
                                                            <Input
                                                                type="number"
                                                                min="-180"
                                                                max="180"
                                                                step="0.0000001"
                                                                placeholder="Enter office longitude"
                                                                value={companyInfo.office_longitude}
                                                                onChange={(e) => setCompanyInfo({...companyInfo, office_longitude: e.target.value})}
                                                                className="h-12 rounded-xl bg-white"
                                                            />
                                                        </Field>
                                                        <div className="sm:col-span-2">
                                                            <Field label="Allowed Radius (metres)">
                                                                <Input
                                                                    type="number"
                                                                    min="25"
                                                                    max="5000"
                                                                    step="1"
                                                                    value={companyInfo.geofence_radius_meters}
                                                                    onChange={(e) => setCompanyInfo({...companyInfo, geofence_radius_meters: e.target.value})}
                                                                    className="h-12 rounded-xl bg-white"
                                                                />
                                                            </Field>
                                                        </div>
                                                    </div>
                                                </div>
                                                <div className="min-w-0 space-y-4">
                                                    <h3 className="text-xs font-black text-[#6B7280] uppercase tracking-widest border-b pb-2">Shift Timings</h3>
                                                    <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 gap-4">
                                                        <Field label="Shift Start">
                                                            <Input 
                                                                type="time" 
                                                                value={companyInfo.shift_start} 
                                                                onChange={(e) => setCompanyInfo({...companyInfo, shift_start: e.target.value})}
                                                                className="min-w-0 max-w-full h-12 rounded-lg"
                                                            />
                                                        </Field>
                                                        <Field label="Shift End">
                                                            <Input 
                                                                type="time" 
                                                                value={companyInfo.shift_end} 
                                                                onChange={(e) => setCompanyInfo({...companyInfo, shift_end: e.target.value})}
                                                                className="min-w-0 max-w-full h-12 rounded-lg"
                                                            />
                                                        </Field>
                                                    </div>
                                                </div>
                                            </div>
                                        </CardContent>
                                    </Card>
                                </div>

                            </>
                        ) : (
                            <>
                                {/* EMPLOYEE: PROFILE */}
                                <div id="section-profile" className="scroll-mt-32">
                                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                        <SectionHeader title="My Profile Details" icon={UserCircle} />
                                        <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 flex flex-col lg:flex-row gap-6 lg:gap-10">
                                            <div className="flex flex-col items-center gap-4 shrink-0">
                                                <Avatar className="h-32 w-32 border-4 border-[#F1F5F9] shadow-inner">
                                                    {user?.profile_picture ? (
                                                        <AuthenticatedImage avatar src={`/api/employees/profile-pictures/${user.profile_picture}`} className="object-cover" />
                                                    ) : (
                                                        <AvatarFallback className="bg-blue-100 text-blue-600 font-black text-4xl">{user?.name?.charAt(0) || user?.username?.charAt(0) || "U"}</AvatarFallback>
                                                    )}
                                                </Avatar>
                                                <Button variant="ghost" onClick={() => setLocation("/employee/profile")} className="text-[10px] font-black underline uppercase text-blue-600">Change Photo</Button>
                                            </div>
                                            <div className="min-w-0 flex-1 grid grid-cols-1 lg:grid-cols-2 gap-5 lg:gap-6">
                                                <Field label="Full Name"><Input value={profileInfo.fullName} onChange={(e) => setProfileInfo({ ...profileInfo, fullName: e.target.value })} className="h-12 rounded-xl bg-white border-[#E5E7EB]" /></Field>
                                                <Field label="Employee ID"><Input readOnly value={`EMP${user?.employee_number || user?.employee_id || "000"}`} className="h-12 rounded-xl bg-slate-50 opacity-60 font-mono" /></Field>
                                                <div className="lg:col-span-2 min-w-0">
                                                    <Field label="Work Email"><Input type="email" value={profileInfo.email} onChange={(e) => setProfileInfo({ ...profileInfo, email: e.target.value })} title={profileInfo.email} className="h-12 w-full rounded-xl bg-white border-[#E5E7EB]" /></Field>
                                                </div>
                                                <Field label="Department"><Input value={profileInfo.department} onChange={(e) => setProfileInfo({ ...profileInfo, department: e.target.value })} className="h-12 rounded-xl bg-white border-[#E5E7EB]" /></Field>
                                            </div>
                                        </CardContent>
                                    </Card>
                                </div>

                                {/* EMPLOYEE: NOTIFICATIONS */}
                                <div id="section-notifications" className="scroll-mt-32">
                                    <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                        <SectionHeader title="My Notifications" icon={Bell} />
                                        <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 space-y-4">
                                            {[
                                                { id: "email_notifications", label: "Email Alerts", desc: "Receive salary and leave updates via email" },
                                                { id: "push_notifications", label: "Push notifications", desc: "Get real-time browser alerts" },
                                                { id: "notify_announcements", label: "Announcement Broadcasts", desc: "Get notified about new company policies" },
                                            ].map((n) => (
                                                <div key={n.id} className="flex min-w-0 items-center justify-between gap-4 p-4 bg-slate-50/50 rounded-2xl border border-slate-100">
                                                    <div className="min-w-0"><p className="text-sm font-bold [overflow-wrap:anywhere]">{n.label}</p><p className="text-[10px] text-[#6B7280] [overflow-wrap:anywhere]">{n.desc}</p></div>
                                                    <Switch 
                                                        className="shrink-0"
                                                        checked={toggles[n.id]} 
                                                        onCheckedChange={(val) => setToggles({...toggles, [n.id]: val})} 
                                                    />
                                                </div>
                                            ))}
                                        </CardContent>
                                    </Card>
                                </div>
                            </>
                        )}

                        {/* SHARED: SECURITY */}
                        <div id="section-security" className="scroll-mt-32">
                            <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                <SectionHeader title="Authentication & Security" icon={Shield} />
                                <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 space-y-6">
                                    {user?.has_google_identity && !user.has_people_password ? (
                                        <div className="rounded-2xl border border-blue-100 bg-blue-50/60 p-5 sm:p-6">
                                            <p className="font-black text-[#1F2937]">This account signs in with Google</p>
                                            <p className="mt-2 text-sm leading-6 text-slate-600">Google accounts do not have a current DigiDARA People password to enter. Use a verified reset code to set an optional People password.</p>
                                            <Button
                                                onClick={() => setLocation(`/forgot-password?email=${encodeURIComponent(user.email)}`)}
                                                className="mt-4 w-full sm:w-auto rounded-xl border border-blue-200 text-blue-600 bg-white hover:bg-blue-100 font-black text-xs min-h-12 uppercase tracking-widest"
                                            >
                                                Set People Password
                                            </Button>
                                        </div>
                                    ) : <>
                                        <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 2xl:grid-cols-3 gap-5 lg:gap-6">
                                            <Field label="Current Password">
                                                <PasswordInput value={passwords.current} onChange={(current) => setPasswords((previous) => ({ ...previous, current }))} />
                                            </Field>
                                            <Field label="New Password">
                                                <PasswordInput value={passwords.new} onChange={(newPassword) => setPasswords((previous) => ({ ...previous, new: newPassword }))} />
                                            </Field>
                                            <Field label="Confirm Password">
                                                <PasswordInput value={passwords.confirm} onChange={(confirm) => setPasswords((previous) => ({ ...previous, confirm }))} />
                                            </Field>
                                        </div>
                                        <Button
                                            onClick={handleUpdateSecurity}
                                            disabled={isSaving}
                                            className="settings-security-button w-full sm:w-auto max-w-full whitespace-normal rounded-xl border border-blue-200 text-blue-600 bg-blue-50 hover:bg-blue-100 font-black text-xs min-h-12 uppercase tracking-widest"
                                        >
                                            {isSaving ? "Processing..." : "Update Security Credentials"}
                                        </Button>
                                    </>}
                                </CardContent>
                            </Card>
                        </div>

                        {/* SHARED: APPEARANCE */}
                        <div id="section-appearance" className="scroll-mt-32">
                            <Card className="bg-white border-[#E5E7EB] rounded-3xl shadow-sm overflow-hidden">
                                <SectionHeader title="Interface Appearance" icon={Sun} />
                                <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8">
                                    <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 2xl:grid-cols-3 gap-4">
                                        {[
                                            { id: 'light', icon: Sun, label: 'Light Mode' },
                                            { id: 'midnight', icon: Moon, label: 'Dark Mode' },
                                            { id: 'system', icon: Monitor, label: 'System' },
                                        ].map((t) => (
                                            <button
                                                key={t.id}
                                                onClick={() => handleThemeChange(t.id)}
                                                className={cn(
                                                    "settings-theme-button min-w-0 p-5 sm:p-6 rounded-2xl border-2 flex flex-col items-center gap-3 transition-all",
                                                    currentTheme === t.id ? "border-[#2563EB] bg-[#2563EB]/5" : "border-slate-100 hover:border-slate-300 bg-slate-50/30"
                                                )}
                                            >
                                                <t.icon className={cn("h-8 w-8", currentTheme === t.id ? "text-[#2563EB]" : "text-slate-400")} />
                                                <span className="max-w-full text-center text-xs font-black uppercase tracking-widest [overflow-wrap:anywhere]">{t.label}</span>
                                            </button>
                                        ))}
                                    </div>
                                </CardContent>
                            </Card>
                        </div>

                    </div>
                </div>
            </div>
        </Layout>
    );
}
