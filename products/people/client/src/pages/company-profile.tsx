import { createContext, useContext, useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
    Building2, MapPin, Phone, Target, Users, Trophy, Wallet,
    Settings2, Palette, Facebook, Instagram, Linkedin, Twitter, Youtube,
    Eye, CheckCircle2, Star, GraduationCap, Briefcase, Edit3, Loader2
} from "lucide-react";
import { cn } from "@/lib/utils";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";

type CompanyProfileData = Record<string, string>;

const EMPTY_PROFILE: CompanyProfileData = {
    companyName: "", brandName: "", companyType: "", industry: "", cinNumber: "",
    incorporationDate: "", companyStatus: "", website: "", isoCertified: "",
    address1: "", address2: "", city: "", state: "", pincode: "", country: "",
    phone: "", whatsapp: "", email: "", facebook: "", instagram: "", linkedin: "",
    twitter: "", youtube: "", mission: "", vision: "", founderName: "", founderTitle: "",
    founderSummary: "", founderBio: "", founderExpertise: "", professionalsTrained: "",
    strategicPartners: "", globalHubs: "", trustScore: "", placementRate: "", careerHighlights: "",
};

type FieldProps = {
    label: string; value: string; name: string;
    badge?: boolean; badgeColor?: string; type?: string;
};

const CompanyProfileFieldContext = createContext<{
    isEditing: boolean;
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
}>({ isEditing: false, onChange: () => undefined });

function Field({ label, value, name, badge = false, badgeColor = "blue", type = "text" }: FieldProps) {
    const { isEditing, onChange } = useContext(CompanyProfileFieldContext);
    const inputId = `field-${name}`;
    return (
        <div className="min-w-0 max-w-full space-y-2.5 group transition-all">
            <label htmlFor={inputId} className="max-w-full text-xs font-bold uppercase tracking-[0.12em] text-[#64748B] ml-1 group-hover:text-[#2563EB] transition-colors [overflow-wrap:anywhere]">{label}</label>
            {isEditing ? (
                <Input id={inputId} name={name} value={value} onChange={onChange} className="w-full min-w-0 max-w-full bg-white text-[#0F172A] border-[#E2E8F0] focus:border-[#2563EB] h-12 rounded-xl font-semibold shadow-sm text-sm px-4" type={type} />
            ) : badge && value ? (
                <Badge className={`max-w-full whitespace-normal rounded-lg px-3 py-1.5 text-xs font-bold uppercase tracking-wider border transition-all [overflow-wrap:anywhere] ${badgeColor === 'green' ? 'bg-emerald-50 text-emerald-700 border-emerald-100 hover:bg-emerald-100' : 'bg-blue-50 text-blue-700 border-blue-100 hover:bg-blue-100'}`}>
                    {value}
                </Badge>
            ) : (
                <p className={cn("min-w-0 max-w-full text-base font-bold tracking-tight ml-1 leading-snug [overflow-wrap:anywhere]", value ? "text-[#0F172A]" : "text-slate-400 italic")}>{value || "Not provided"}</p>
            )}
        </div>
    );
}

// Every social card must show the account it actually links to, so the address
// on screen can be checked against the real profile instead of a generic
// caption standing in for it.
const socialAddress = (href: string) => href.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/+$/, "");

const isSafeHttpUrl = (href: string) => {
    try {
        const url = new URL(href);
        return url.protocol === "http:" || url.protocol === "https:";
    } catch {
        return false;
    }
};

export default function CompanyProfile() {
    const [isEditing, setIsEditing] = useState(false);
    const [data, setData] = useState<CompanyProfileData>(EMPTY_PROFILE);
    const [savedData, setSavedData] = useState<CompanyProfileData>(EMPTY_PROFILE);
    const [loading, setLoading] = useState(true);
    const [saving, setSaving] = useState(false);

    useEffect(() => {
        const loadProfile = async () => {
            try {
                const response = await fetchWithAuth('/api/company/');
                const body = await response.json();
                if (!response.ok || !body.success) throw new Error(body.message || 'Failed to load company profile.');
                const profile = body.data || {};
                const details = profile.profile_details || {};
                const next = {
                    ...EMPTY_PROFILE,
                    ...details,
                    companyName: profile.company_name || "",
                    cinNumber: profile.tax_id || "",
                    phone: profile.contact || "",
                    email: profile.support_email || "",
                    address1: details.address1 || profile.address || "",
                };
                setData(next);
                setSavedData(next);
            } catch (error: any) {
                toast.error(error.message || 'Failed to load company profile.');
            } finally {
                setLoading(false);
            }
        };
        loadProfile();
    }, []);

    const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
        setData(prev => ({ ...prev, [e.target.name]: e.target.value }));
    };

    const handleSave = async () => {
        if (!data.companyName.trim()) {
            toast.error('Legal company name is required.');
            return;
        }
        const invalidUrlField = ['website', 'facebook', 'instagram', 'linkedin', 'twitter', 'youtube']
            .find((field) => data[field].trim() && !isSafeHttpUrl(data[field].trim()));
        if (invalidUrlField) {
            toast.error('Website and social links must use an http:// or https:// URL.');
            return;
        }
        setSaving(true);
        try {
            const { companyName, cinNumber, phone, email, ...profileDetails } = data;
            const response = await fetchWithAuth('/api/company/', {
                method: 'POST',
                body: JSON.stringify({
                    company_name: companyName.trim(), tax_id: cinNumber, contact: phone,
                    support_email: email, address: data.address1, profile_details: profileDetails,
                }),
            });
            const body = await response.json();
            if (!response.ok || !body.success) throw new Error(body.message || 'Failed to save company profile.');
            setSavedData(data);
            setIsEditing(false);
            toast.success('Company profile saved.');
        } catch (error: any) {
            toast.error(error.message || 'Failed to save company profile.');
        } finally {
            setSaving(false);
        }
    };

    const impactMetrics = [
        { icon: GraduationCap, value: data.professionalsTrained, name: 'professionalsTrained', label: "Professionals Trained", color: "text-blue-700", bg: "bg-blue-50", border: "border-blue-100" },
        { icon: Building2, value: data.strategicPartners, name: 'strategicPartners', label: "Strategic Partners", color: "text-emerald-700", bg: "bg-emerald-50", border: "border-emerald-100" },
        { icon: Target, value: data.globalHubs, name: 'globalHubs', label: "Global Hubs", color: "text-rose-700", bg: "bg-rose-50", border: "border-rose-100" },
        { icon: Star, value: data.trustScore, name: 'trustScore', label: "Trust Score", color: "text-amber-700", bg: "bg-amber-50", border: "border-amber-100" },
        { icon: CheckCircle2, value: data.placementRate, name: 'placementRate', label: "Placement Rate", color: "text-cyan-700", bg: "bg-cyan-50", border: "border-cyan-100" },
    ];

    if (loading) return <Layout><div className="flex h-[60vh] items-center justify-center"><Loader2 className="h-8 w-8 animate-spin text-blue-600" /><span className="ml-3 font-semibold text-slate-600">Loading company profile...</span></div></Layout>;

    return (
        <CompanyProfileFieldContext.Provider value={{ isEditing, onChange: handleChange }}>
        <Layout>
            <div className="company-profile-page max-w-7xl mx-auto space-y-8 pb-20">
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-6 bg-white p-6 sm:p-8 rounded-3xl border border-[#E2E8F0] shadow-xl shadow-blue-900/5 relative overflow-hidden mt-6">
                    <div className="absolute top-0 right-0 w-[600px] h-[600px] bg-gradient-to-br from-blue-500/10 to-transparent rounded-full blur-[100px] -mr-40 -mt-40 pointer-events-none" />
                    <div className="absolute bottom-0 left-0 w-[400px] h-[400px] bg-blue-500/5 rounded-full blur-[80px] -ml-20 -mb-20 pointer-events-none" />
                    
                    <div className="relative z-10 flex items-center gap-5 sm:gap-6">
                        <div className="p-4 bg-gradient-to-br from-blue-600 to-blue-800 rounded-2xl shadow-xl shadow-blue-500/30">
                            <Building2 className="h-8 w-8 text-white" />
                        </div>
                        <div>
                            <h1 className="text-2xl sm:text-3xl font-black font-display text-[#0F172A] tracking-tight uppercase mb-1">Company Profile</h1>
                            <div className="flex items-center gap-3">
                                <span className="w-6 h-0.5 bg-blue-600 rounded-full"></span>
                                <p className="text-[#64748B] text-xs font-bold uppercase tracking-[0.15em]">Corporate Identity</p>
                            </div>
                        </div>
                    </div>
                    {isEditing ? (
                        <div className="flex gap-4 relative z-10 w-full md:w-auto">
                            <Button variant="ghost" disabled={saving} onClick={() => { setData(savedData); setIsEditing(false); }} className="company-profile-action rounded-xl text-[#64748B] hover:text-[#0F172A] hover:bg-slate-50 h-12 px-6 font-bold text-xs uppercase tracking-widest border border-slate-200">Cancel</Button>
                            <Button disabled={saving} onClick={handleSave} className="company-profile-action rounded-xl bg-blue-600 text-white hover:bg-blue-700 h-12 px-6 font-bold text-xs uppercase tracking-widest shadow-xl shadow-blue-600/30 transition-all active:scale-95">{saving ? <><Loader2 className="mr-2 h-4 w-4 animate-spin" />Saving...</> : 'Save Changes'}</Button>
                        </div>
                    ) : (
                        <div className="relative z-10 w-full md:w-auto">
                            <Button onClick={() => setIsEditing(true)} className="company-profile-action w-full md:w-auto rounded-xl bg-slate-900 text-white hover:bg-black h-12 px-6 font-bold text-xs uppercase tracking-widest shadow-xl shadow-black/10 transition-all hover:scale-[1.02] active:scale-95 flex items-center justify-center gap-2">
                                <Edit3 className="w-4 h-4 shadow-sm" /> Edit Profile
                            </Button>
                        </div>
                    )}
                </div>

                {/* 1. Basic Information */}
                <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white transition-transform duration-500 hover:shadow-blue-900/5">
                    <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                        <CardTitle className="text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                            <span className="p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm"><Building2 className="h-5 w-5 sm:h-6 sm:w-6 text-blue-600" /></span>
                            Organization Details
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="grid min-w-0 grid-cols-[repeat(auto-fit,minmax(min(100%,15rem),1fr))] gap-x-6 gap-y-7 p-5 sm:p-6 lg:p-8">
                        <Field label="Legal Company Name" name="companyName" value={data.companyName} />
                        <Field label="Brand / Trading Name" name="brandName" value={data.brandName} />
                        <Field label="Entity Type" name="companyType" value={data.companyType} />
                        <Field label="Core Industry" name="industry" value={data.industry} />
                        <Field label="CIN Number" name="cinNumber" value={data.cinNumber} />
                        <Field label="Incorporation Date" name="incorporationDate" value={data.incorporationDate} />
                        <div className="min-w-0"><Field label="Official Website" name="website" value={data.website} /></div>
                        <Field label="Operational Status" name="companyStatus" value={data.companyStatus} badge={true} badgeColor="green" />
                        <Field label="ISO Compliance" name="isoCertified" value={data.isoCertified} badge={true} />
                    </CardContent>
                </Card>

                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                    {/* 2. Registered Address */}
                    <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white group">
                        <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                            <CardTitle className="text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                                <span className="p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm group-hover:scale-110 transition-transform"><MapPin className="h-5 w-5 sm:h-6 sm:w-6 text-blue-600" /></span>
                                Registered Address
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 sm:p-6 lg:p-8 grid grid-cols-1 sm:grid-cols-2 gap-x-6 gap-y-7">
                            <div className="sm:col-span-2"><Field label="Address Line 1" name="address1" value={data.address1} /></div>
                            <div className="sm:col-span-2"><Field label="Address Line 2" name="address2" value={data.address2} /></div>
                            <Field label="City" name="city" value={data.city} />
                            <Field label="State" name="state" value={data.state} />
                            <Field label="Pincode" name="pincode" value={data.pincode} />
                            <Field label="Country" name="country" value={data.country} />
                        </CardContent>
                    </Card>

                    {/* 3. Contact Info */}
                    <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white group">
                        <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                            <CardTitle className="text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                                <span className="p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm group-hover:scale-110 transition-transform"><Phone className="h-5 w-5 sm:h-6 sm:w-6 text-blue-600" /></span>
                                Contact Support
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 sm:p-6 lg:p-8 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-1 gap-7">
                            <Field label="Primary Contact" name="phone" value={data.phone} />
                            <Field label="WhatsApp Business" name="whatsapp" value={data.whatsapp} />
                            <Field label="Enterprise Email" name="email" value={data.email} />
                            <Field label="Corporate Website" name="website" value={data.website} />
                        </CardContent>
                    </Card>
                </div>

                {/* 4. Social Links */}
                <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white overflow-hidden">
                    <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                        <CardTitle className="text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                            <span className="p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm"><Users className="h-5 w-5 sm:h-6 sm:w-6 text-blue-600" /></span>
                            Global Presence
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-5 sm:p-6 lg:p-8">
                        {isEditing ? (
                            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-7">
                                <Field label="Facebook" name="facebook" value={data.facebook} />
                                <Field label="Instagram" name="instagram" value={data.instagram} />
                                <Field label="LinkedIn" name="linkedin" value={data.linkedin} />
                                <Field label="Twitter/X" name="twitter" value={data.twitter} />
                                <Field label="YouTube" name="youtube" value={data.youtube} />
                            </div>
                        ) : (
                            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-5">
                                {[
                                    { href: data.facebook, icon: Facebook, bg: "bg-blue-50/50", border: "border-blue-100", text: "text-blue-700", iconCol: "text-blue-600", label: "Facebook" },
                                    { href: data.instagram, icon: Instagram, bg: "bg-rose-50/50", border: "border-rose-100", text: "text-rose-700", iconCol: "text-rose-600", label: "Instagram" },
                                    { href: data.linkedin, icon: Linkedin, bg: "bg-sky-50/50", border: "border-sky-100", text: "text-sky-700", iconCol: "text-sky-600", label: "LinkedIn" },
                                    { href: data.twitter, icon: Twitter, bg: "bg-slate-50/50", border: "border-slate-200", text: "text-slate-700", iconCol: "text-slate-900", label: "Twitter / X" },
                                    { href: data.youtube, icon: Youtube, bg: "bg-red-50/50", border: "border-red-100", text: "text-red-700", iconCol: "text-red-600", label: "YouTube" }
                                ].filter((social) => isSafeHttpUrl(social.href.trim())).map((social) => (
                                    <a
                                        key={social.label}
                                        title={social.href}
                                        href={social.href}
                                        target="_blank"
                                        rel="noreferrer"
                                        className={cn(
                                            "flex flex-col items-center justify-center gap-4 p-5 sm:p-6 rounded-2xl border transition-all duration-500 hover:-translate-y-2 hover:shadow-2xl hover:shadow-black/5 group bg-white",
                                            social.border
                                        )}
                                    >
                                        <div className={cn("p-4 rounded-2xl shadow-sm transform transition-all duration-500 group-hover:rotate-[20deg] group-hover:scale-110", social.bg)}>
                                            <social.icon className={cn("h-6 w-6", social.iconCol)} />
                                        </div>
                                        <div className="text-center">
                                            <p className={cn("text-sm font-black uppercase tracking-[0.2em] mb-1", social.text)}>{social.label}</p>
                                            <p className="text-[11px] font-bold text-slate-400 break-all">{socialAddress(social.href)}</p>
                                        </div>
                                    </a>
                                ))}
                            </div>
                        )}
                    </CardContent>
                </Card>

                {/* 5. Mission & Vision */}
                {/* 5. Mission & Vision */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white overflow-hidden group">
                        <CardHeader className="bg-blue-600 p-8 text-center items-center justify-center flex flex-col relative overflow-hidden">
                            <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded-full -mr-20 -mt-20 blur-3xl" />
                            <div className="bg-white/20 backdrop-blur-md p-4 rounded-2xl mb-4 group-hover:scale-110 transition-transform duration-500 shadow-xl border border-white/30">
                                <Target className="h-7 w-7 text-white" />
                            </div>
                            <CardTitle className="text-xl sm:text-2xl font-black text-white uppercase tracking-[0.15em] font-display">Our Mission</CardTitle>
                        </CardHeader>
                        <CardContent className="p-6 lg:p-8">
                            {isEditing ? (
                                <div>
                                    <label htmlFor="mission" className="sr-only">Mission</label>
                                    <Textarea id="mission" name="mission" value={data.mission} onChange={handleChange} className="min-h-[160px] bg-white text-[#0F172A] border-[#E2E8F0] rounded-xl p-4 font-semibold text-sm leading-relaxed focus:border-blue-600" />
                                </div>
                            ) : (
                                <p className={cn("leading-relaxed text-center font-semibold text-sm sm:text-base italic tracking-tight", data.mission ? "text-[#475569]" : "text-slate-400")}>{data.mission ? `"${data.mission}"` : 'Mission not provided.'}</p>
                            )}
                        </CardContent>
                    </Card>

                    <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white overflow-hidden group">
                        <CardHeader className="bg-emerald-600 p-8 text-center items-center justify-center flex flex-col relative overflow-hidden">
                            <div className="absolute top-0 left-0 w-64 h-64 bg-white/10 rounded-full -ml-20 -mt-20 blur-3xl" />
                            <div className="bg-white/20 backdrop-blur-md p-4 rounded-2xl mb-4 group-hover:scale-110 transition-transform duration-500 shadow-xl border border-white/30">
                                <Eye className="h-7 w-7 text-white" />
                            </div>
                            <CardTitle className="text-xl sm:text-2xl font-black text-white uppercase tracking-[0.15em] font-display">Our Vision</CardTitle>
                        </CardHeader>
                        <CardContent className="p-6 lg:p-8">
                            {isEditing ? (
                                <div>
                                    <label htmlFor="vision" className="sr-only">Vision</label>
                                    <Textarea id="vision" name="vision" value={data.vision} onChange={handleChange} className="min-h-[160px] bg-white text-[#0F172A] border-[#E2E8F0] rounded-xl p-4 font-semibold text-sm leading-relaxed focus:border-emerald-600" />
                                </div>
                            ) : (
                                <p className={cn("leading-relaxed text-center font-semibold text-sm sm:text-base italic tracking-tight", data.vision ? "text-[#475569]" : "text-slate-400")}>{data.vision ? `"${data.vision}"` : 'Vision not provided.'}</p>
                            )}
                        </CardContent>
                    </Card>
                </div>

                {/* 6. Leadership */}
                <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white">
                    <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                        <CardTitle className="text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                            <span className="p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm"><Users className="h-5 w-5 sm:h-6 sm:w-6 text-blue-600" /></span>
                            Strategic Leadership
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-5 sm:p-6 lg:p-8">
                        <div className="grid grid-cols-1 gap-6">
                            <div className="border border-slate-100 rounded-3xl p-6 md:p-8 flex flex-col lg:flex-row items-center gap-6 md:gap-8 bg-white shadow-sm hover:shadow-2xl hover:shadow-blue-900/10 transition-all duration-500 group relative overflow-auto">
                                <div className="absolute top-0 right-0 w-32 h-32 bg-blue-50 rounded-full -mr-16 -mt-16 group-hover:scale-150 transition-transform duration-700 pointer-events-none" />
                                <Avatar className="h-24 w-24 md:h-28 md:w-28 border-4 border-white shadow-2xl group-hover:scale-105 transition-transform duration-500 shrink-0 relative z-10">
                                    <AvatarFallback className="bg-gradient-to-br from-blue-600 to-blue-900 text-white font-black text-2xl md:text-3xl uppercase">{data.founderName ? data.founderName.split(/\s+/).map(part => part[0]).slice(0, 2).join('') : '?'}</AvatarFallback>
                                </Avatar>
                                <div className="relative z-10 text-center lg:text-left min-w-0 flex-1">
                                    {isEditing ? <div className="grid gap-4"><Field label="Leader Name" name="founderName" value={data.founderName} /><Field label="Role / Title" name="founderTitle" value={data.founderTitle} /><Field label="Leadership Summary" name="founderSummary" value={data.founderSummary} /></div> : <>
                                        <h3 className="font-black text-xl sm:text-2xl text-[#0F172A] uppercase tracking-tighter mb-2 break-words leading-tight">{data.founderName || 'Leadership details not provided'}</h3>
                                        {data.founderTitle && <p className="font-black text-blue-600 flex items-center justify-center lg:justify-start gap-2 mt-3 text-xs sm:text-sm uppercase tracking-[0.15em] bg-blue-50 w-fit mx-auto lg:mx-0 px-4 py-2 rounded-full"><Briefcase className="h-4 w-4" /> {data.founderTitle}</p>}
                                        {data.founderSummary && <p className="text-sm text-slate-500 mt-4 font-bold uppercase tracking-widest opacity-80 leading-relaxed max-w-xl">{data.founderSummary}</p>}
                                    </>}
                                </div>
                            </div>

                            {/* Professional Biography Section */}
                            <div className="mt-6 pt-6 border-t border-slate-200">
                                <h4 className="text-sm font-bold text-[#0F172A] uppercase tracking-widest mb-3 flex items-center gap-2">
                                    <span className="w-1.5 h-1.5 bg-blue-600 rounded-full"></span>
                                    Professional Biography
                                </h4>
                                {isEditing ? (
                                    <div>
                                        <label htmlFor="founderBio" className="sr-only">Professional Biography</label>
                                        <Textarea id="founderBio" name="founderBio" value={data.founderBio} onChange={handleChange} placeholder="Add the leader's professional biography" className="min-h-[140px]" />
                                    </div>
                                ) : <p className={cn("text-sm leading-relaxed whitespace-pre-line", data.founderBio ? "text-slate-600" : "text-slate-400 italic")}>{data.founderBio || 'Professional biography not provided.'}</p>}
                            </div>

                            {/* Expertise Areas */}
                            <div className="mt-6 pt-6 border-t border-slate-200">
                                <h4 className="text-sm font-bold text-[#0F172A] uppercase tracking-widest mb-3 flex items-center gap-2">
                                    <span className="w-1.5 h-1.5 bg-blue-600 rounded-full"></span>
                                    Area of Expertise
                                </h4>
                                {isEditing ? <Field label="Expertise (comma separated)" name="founderExpertise" value={data.founderExpertise} /> : <div className="flex flex-wrap gap-2">{data.founderExpertise ? data.founderExpertise.split(',').map(item => item.trim()).filter(Boolean).map(item => <Badge key={item} className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">{item}</Badge>) : <p className="text-sm text-slate-400 italic">Expertise areas not provided.</p>}</div>}
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* 7. Achievements */}
                <Card className="border-none shadow-2xl shadow-slate-200/50 rounded-[40px] bg-white overflow-hidden">
                    <CardHeader className="bg-slate-50/50 border-b border-slate-100 p-5 sm:p-6 lg:p-8">
                        <CardTitle className="min-w-0 text-lg sm:text-xl font-black text-[#0F172A] flex items-center gap-3 sm:gap-4 uppercase tracking-widest font-display">
                            <span className="shrink-0 p-2.5 sm:p-3 bg-white rounded-xl border border-slate-200 shadow-sm"><Trophy className="h-5 w-5 sm:h-6 sm:w-6 text-amber-500" /></span>
                            Impact Metrics
                        </CardTitle>
                    </CardHeader>
                    <CardContent className="p-4 sm:p-6 lg:p-8">
                        <div className="flex flex-wrap items-stretch justify-center gap-4 sm:gap-6 xl:gap-8">
                            {impactMetrics.map((item) => (
                                <div key={item.label} className={cn(
                                    "flex min-h-[220px] w-full min-w-0 flex-col items-center justify-center overflow-hidden rounded-2xl border bg-white p-5 text-center transition-all duration-500 hover:-translate-y-2 hover:shadow-2xl sm:w-[calc(50%-0.75rem)] sm:p-6 md:w-[calc(33.333%-1rem)] xl:w-[calc(20%-1.6rem)] group",
                                    item.border
                                )}>
                                    <div className={cn("shrink-0 p-3.5 rounded-xl shadow-sm flex items-center justify-center mb-5 group-hover:rotate-[15deg] transition-all duration-500", item.bg)}>
                                        <item.icon className={cn("h-6 w-6", item.color)} />
                                    </div>
                                    {isEditing ? <Input name={item.name} value={item.value} onChange={handleChange} placeholder="Add value" className="mb-3 text-center text-lg font-bold" /> : <p className={cn("max-w-full text-2xl sm:text-3xl font-black tracking-tighter mb-3 break-words", item.value ? "text-[#0F172A]" : "text-slate-300")}>{item.value || '—'}</p>}
                                    <div className="shrink-0 h-1 w-8 bg-slate-100 mb-4 group-hover:w-16 transition-all duration-500 rounded-full" />
                                    <p className="flex min-h-[2.75rem] w-full max-w-full items-center justify-center text-[11px] font-black uppercase leading-relaxed tracking-[0.2em] text-slate-500 [overflow-wrap:anywhere]">{item.label}</p>
                                </div>
                            ))}
                        </div>

                        {/* Career Highlights */}
                        <div className="mt-6 pt-6 border-t border-slate-200">
                            <h4 className="text-sm font-bold text-[#0F172A] uppercase tracking-widest mb-4 flex items-center gap-2">
                                <span className="w-1.5 h-1.5 bg-emerald-600 rounded-full"></span>
                                Career Highlights
                            </h4>
                            {isEditing ? <Textarea name="careerHighlights" value={data.careerHighlights} onChange={handleChange} placeholder="Add one career highlight per line" className="min-h-[140px]" /> : <div className="space-y-3">{data.careerHighlights ? data.careerHighlights.split('\n').map(item => item.trim()).filter(Boolean).map(item => <div key={item} className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg"><Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" /><p className="text-sm text-slate-600">{item}</p></div>) : <p className="text-sm text-slate-400 italic">Career highlights not provided.</p>}</div>}
                        </div>
                    </CardContent>
                                </Card>

                <div className="flex flex-col items-center justify-center pt-12 border-t border-slate-100 mt-8">
                    <div className="w-12 h-[1px] bg-slate-200"></div>
                    <CheckCircle2 className="h-5 w-5 text-emerald-500" />
                    <div className="w-12 h-[1px] bg-slate-200"></div>
                </div>
                
            </div>
        </Layout>
        </CompanyProfileFieldContext.Provider>
    );
}
