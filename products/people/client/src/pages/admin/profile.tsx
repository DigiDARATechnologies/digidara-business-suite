import { useState, useEffect, memo } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { 
    User, 
    Mail, 
    Phone, 
    Shield, 
    Edit, 
    Save, 
    X, 
    Lock, 
    CheckCircle2,
    Calendar,
    Briefcase
} from "lucide-react";
import { useAuth } from "@/hooks/use-auth-hook";
import { toast } from "sonner";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

const getInitials = (name: string) => {
    return name.split(' ').map(n => (n[0] || '')).join('').substring(0, 2).toUpperCase();
};

const Field = memo(({ label, name, value, type = "text", required = false, isEditing, formData, setFormData }: any) => {
    // Local state for the input value to prevent parent re-renders while typing
    const [localValue, setLocalValue] = useState(formData[name] || "");

    // Sync local value when formData actually changes (e.g. from fetch)
    useEffect(() => {
        setLocalValue(formData[name] || "");
    }, [formData[name]]);

    const handleBlur = () => {
        if (localValue !== formData[name]) {
            setFormData((prev: any) => ({ ...prev, [name]: localValue }));
        }
    };

    return (
        <div className="space-y-2">
            <Label className="text-[11px] font-black text-[#6B7280] uppercase tracking-widest flex items-center gap-1.5 px-1">
                {label} {required && <span className="text-blue-400">*</span>}
            </Label>
            {isEditing ? (
                <Input
                    name={name}
                    type={type}
                    value={localValue}
                    onChange={(e) => setLocalValue(e.target.value)}
                    onBlur={handleBlur}
                    className="bg-[#F8F6F1] border-[#E5E7EB] text-[#1F2937] h-12 rounded-xl focus:border-[#4A7BF0] transition-all"
                />
            ) : (
                <div className="bg-[#F8F6F1]/60 border border-[#E5E7EB] p-4 rounded-xl text-[#1F2937] font-medium min-h-[48px] flex items-center">
                    {value || "—"}
                </div>
            )}
        </div>
    );
});

export default function AdminProfile() {
    const { user, updateUser } = useAuth();
    const [isEditing, setIsEditing] = useState(false);
    const [loading, setLoading] = useState(false);
    const [pageLoading, setPageLoading] = useState(true);
    const [formData, setFormData] = useState({
        name: user?.name || "",
        email: user?.email || "",
        phone: (user as any)?.phone || "",
        username: user?.username || "",
        role: "Administrator",
        status: "Active"
    });
    const [refetchTrigger, setRefetchTrigger] = useState(0);

    useEffect(() => {
        const fetchProfile = async () => {
            if (!user?.employee_id) {
                setPageLoading(false);
                return;
            }
            try {
                const res = await fetchWithAuth(`/api/employees/${user.employee_id}`);
                const json = await res.json();
                if (json.success && json.data) {
                    const data = json.data;
                    const name = `${data.first_name || ""} ${data.last_name || ""}`.trim();
                    setFormData({
                        name: name || user.name || "",
                        email: data.email || user.email || "",
                        phone: data.phone || (user as any).phone || "",
                        username: data.username || user.username || "",
                        role: data.role || "Administrator",
                        status: data.status || "Active"
                    });
                }
            } catch (error) {
                console.error("Failed to fetch admin profile:", error);
            } finally {
                setPageLoading(false);
            }
        };

        fetchProfile();
    }, [user?.employee_id, refetchTrigger]);

    const handleSave = async () => {
        // Validation
        if (!formData.name || !formData.email || !formData.username) {
            toast.error("Please fill in all required fields ❌");
            return;
        }

        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(formData.email)) {
            toast.error("Please enter a valid email address 📧");
            return;
        }

        setLoading(true);
        try {
            const parts = formData.name.split(' ');
            const firstName = parts[0];
            const lastName = parts.slice(1).join(' ');

            const res = await fetchWithAuth(`/api/employees/${user?.employee_id}`, {
                method: 'PUT',
                body: JSON.stringify({
                    first_name: firstName,
                    last_name: lastName,
                    email: formData.email,
                    phone: formData.phone,
                    username: formData.username
                })
            });

            const json = await res.json();
            
            if (json.success) {
                toast.success("Profile updated successfully! ✨");
                
                // Update local auth context to reflect changes everywhere
                updateUser({
                    ...user!,
                    name: formData.name,
                    email: formData.email,
                    username: formData.username
                });
                
                setRefetchTrigger(prev => prev + 1);
                setIsEditing(false);
            } else {
                toast.error(json.message || "Failed to update profile");
            }
        } catch (error) {
            toast.error("An error occurred while saving profile");
        } finally {
            setLoading(false);
        }
    };

    const handleCancel = () => {
        setIsEditing(false);
        // Refresh from user context to reset
        if (user) {
            setFormData({
                name: user.name || "Rajan Periyanayagam",
                email: user.email || "admin@digidaratechnologies.com",
                phone: (user as any).phone || "+91 9500406945",
                username: user.username || "admin_rajan",
                role: "Administrator",
                status: "Active"
            });
        }
    };

    if (pageLoading) {
        return (
            <Layout>
                <div className="flex items-center justify-center min-h-[60vh]">
                    <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
                </div>
            </Layout>
        );
    }

    return (
        <Layout>
            <div className="max-w-5xl mx-auto space-y-8 pb-16 animate-in fade-in duration-500">
                
                {/* Header Section */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6">
                    <div>
                        <h1 className="text-4xl font-display font-black text-[#1F2937] tracking-tight uppercase">Admin Profile</h1>
                        <p className="text-[#6B7280] mt-2 text-sm font-medium">Manage your administrative identity and security credentials.</p>
                    </div>
                    <div className="flex gap-3 w-full md:w-auto">
                        {!isEditing ? (
                            <Button 
                                onClick={() => setIsEditing(true)}
                                className="w-full md:w-auto bg-[#4A7BF0] hover:bg-[#2456E5] text-[var(--text-primary)] rounded-xl px-8 h-12 font-black text-xs uppercase tracking-widest shadow-lg shadow-blue-500/20 transition-all hover:scale-105"
                            >
                                <Edit className="w-4 h-4 mr-2" /> Edit Profile
                            </Button>
                        ) : (
                            <>
                                <Button 
                                    onClick={handleCancel}
                                    variant="ghost"
                                    className="flex-1 md:flex-none text-[#6B7280] hover:text-[#1F2937] hover:bg-[#334155] rounded-xl px-8 h-12 font-black text-xs uppercase tracking-widest"
                                >
                                    <X className="w-4 h-4 mr-2" /> Cancel
                                </Button>
                                <Button 
                                    onClick={handleSave}
                                    disabled={loading}
                                    className="flex-1 md:flex-none bg-[#22C55E] hover:bg-[#22C55E]/90 text-[var(--text-primary)] rounded-xl px-8 h-12 font-black text-xs uppercase tracking-widest shadow-lg shadow-[#22C55E]/20"
                                >
                                    {loading ? "Saving..." : <><Save className="w-4 h-4 mr-2" /> Save Changes</>}
                                </Button>
                            </>
                        )}
                    </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
                    
                    {/* PROFILE OVERVIEW CARD */}
                    <div className="lg:col-span-4 translate-y-0">
                        <Card className="bg-white border-[#E5E7EB] rounded-[2rem] overflow-hidden shadow-sm h-full">
                            <CardContent className="p-8 flex flex-col items-center text-center space-y-6">
                                <div className="relative group">
                                    <div className="absolute inset-0 bg-blue-500/20 rounded-full blur-2xl group-hover:bg-blue-500/30 transition-all"></div>
                                    <Avatar className="h-40 w-40 border-4 border-[var(--bg-main)]/10 shadow-sm relative z-10">
                                        <AvatarFallback className="bg-gradient-to-br from-[#FFFFFF] to-[#F8F6F1] text-4xl font-black text-[#1F2937] uppercase">
                                            {getInitials(formData.name)}
                                        </AvatarFallback>
                                    </Avatar>
                                </div>
                                
                                <div className="space-y-2 relative z-10 w-full">
                                    <h2 className="text-2xl font-black text-[var(--text-primary)] truncate">{formData.name}</h2>
                                    <div className="flex items-center justify-center gap-2">
                                        <Badge className="bg-blue-500/20 text-blue-400 border-none px-3 py-1 font-black text-[10px] uppercase tracking-widest">
                                            {formData.role}
                                        </Badge>
                                        <Badge className="bg-green-500/20 text-green-400 border-none px-3 py-1 font-black text-[10px] uppercase tracking-widest flex items-center gap-1">
                                            <div className="h-1.5 w-1.5 rounded-full bg-green-400 animate-pulse"></div>
                                            {formData.status}
                                        </Badge>
                                    </div>
                                </div>

                                <div className="w-full pt-6 border-t border-[var(--bg-main)]/5 space-y-4">
                                    <div className="flex items-center gap-4 text-left p-4 rounded-2xl bg-[#F8F6F1]/50 border border-[#E5E7EB]">
                                        <div className="p-2 bg-blue-500/10 rounded-xl"><Mail className="h-4 w-4 text-blue-400" /></div>
                                        <div className="min-w-0 flex-1">
                                            <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">Email Address</p>
                                            <p className="text-[var(--text-primary)] font-medium truncate">{formData.email}</p>
                                        </div>
                                    </div>
                                    <div className="flex items-center gap-4 text-left p-4 rounded-2xl bg-[#F8F6F1]/50 border border-[#E5E7EB]">
                                        <div className="p-2 bg-blue-500/10 rounded-xl"><Phone className="h-4 w-4 text-blue-400" /></div>
                                        <div className="min-w-0 flex-1">
                                            <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest">Phone Number</p>
                                            <p className="text-[var(--text-primary)] font-medium truncate">{formData.phone}</p>
                                        </div>
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    </div>

                    {/* DETAILS AND SECURITY */}
                    <div className="lg:col-span-8 space-y-8">
                        
                        {/* PERSONAL DETAILS SECTION */}
                        <Card className="bg-white border-[#E5E7EB] rounded-[2rem] shadow-sm">
                            <div className="p-8 border-b border-[#E5E7EB] flex items-center justify-between bg-[#F3F4F6]/30">
                                <h3 className="text-lg font-black text-[var(--text-primary)] uppercase tracking-widest flex items-center gap-3">
                                    <User className="h-5 w-5 text-blue-400" /> Personal Identity
                                </h3>
                                {!isEditing && <Badge variant="outline" className="border-[#E5E7EB] text-[#4A7BF0] font-black text-[9px] uppercase tracking-widest">Verified Account</Badge>}
                            </div>
                            <CardContent className="p-8 grid grid-cols-1 md:grid-cols-2 gap-8">
                                <Field label="Full Name" name="name" value={formData.name} required isEditing={isEditing} formData={formData} setFormData={setFormData} />
                                <Field label="Username" name="username" value={formData.username} required isEditing={isEditing} formData={formData} setFormData={setFormData} />
                                <Field label="Email Address" name="email" value={formData.email} type="email" required isEditing={isEditing} formData={formData} setFormData={setFormData} />
                                <Field label="Phone Number" name="phone" value={formData.phone} type="tel" isEditing={isEditing} formData={formData} setFormData={setFormData} />
                            </CardContent>
                        </Card>

                        {/* SECURITY SECTION */}
                        <Card className="bg-white border-[#E5E7EB] rounded-[2rem] shadow-sm overflow-hidden">
                            <div className="p-8 border-b border-[#E5E7EB] bg-[#F3F4F6]/30">
                                <h3 className="text-lg font-black text-[var(--text-primary)] uppercase tracking-widest flex items-center gap-3">
                                    <Shield className="h-5 w-5 text-blue-400" /> Security Vector
                                </h3>
                            </div>
                            <CardContent className="p-8 flex flex-col md:flex-row justify-between items-center gap-8">
                                <div className="space-y-2 text-center md:text-left">
                                    <Label className="text-[11px] font-black text-[#6B7280] uppercase tracking-widest">Account Password</Label>
                                    <div className="flex items-center gap-3 justify-center md:justify-start">
                                        <div className="flex gap-1.5">
                                            {[1,2,3,4,5,6,7,8].map(i => <div key={i} className="h-1.5 w-1.5 rounded-full bg-[#6B7280]/40"></div>)}
                                        </div>
                                        <Badge className="bg-green-500/10 text-green-400 border-none font-black text-[9px] px-2 py-0">ENCRYPTED</Badge>
                                    </div>
                                    <p className="text-[11px] text-[#6B7280] italic mt-1 font-medium">Last updated on 14 Mar 2026</p>
                                </div>
                                <Button 
                                    className="w-full md:w-auto bg-[#334155] hover:bg-[#334155]/80 text-[#1F2937] rounded-xl border border-[#E5E7EB] px-8 h-12 font-black text-xs uppercase tracking-widest transition-all"
                                    onClick={() => toast.info("Password change protocol initiated 🔐")}
                                >
                                    Change Password
                                </Button>
                            </CardContent>
                        </Card>
                    </div>
                </div>
            </div>
        </Layout>
    );
}
