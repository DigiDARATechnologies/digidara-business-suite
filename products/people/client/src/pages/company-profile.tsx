import { useState } from "react";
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
    Upload, Eye, CheckCircle2, Star, GraduationCap, Briefcase, Edit3
} from "lucide-react";
import { cn } from "@/lib/utils";

const IMPACT_METRICS = [
    { icon: GraduationCap, value: "1k+", label: "Professionals Trained", color: "text-blue-700", bg: "bg-blue-50", border: "border-blue-100" },
    { icon: Building2, value: "50+", label: "Strategic Partners", color: "text-emerald-700", bg: "bg-emerald-50", border: "border-emerald-100" },
    { icon: Target, value: "5+", label: "Global Hubs", color: "text-rose-700", bg: "bg-rose-50", border: "border-rose-100" },
    { icon: Star, value: "4.8", label: "Trust Score", color: "text-amber-700", bg: "bg-amber-50", border: "border-amber-100" },
    { icon: CheckCircle2, value: "95%", label: "Placement Rate", color: "text-cyan-700", bg: "bg-cyan-50", border: "border-cyan-100" },
] as const;

// Every social card must show the account it actually links to, so the address
// on screen can be checked against the real profile instead of a generic
// caption standing in for it.
const socialAddress = (href: string) => href.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/+$/, "");

export default function CompanyProfile() {
    const [isEditing, setIsEditing] = useState(false);
    const [data, setData] = useState({
        companyName: "DigiDARA Technologies Private Limited",
        brandName: "DigiDARA Technologies",
        companyType: "Private Limited Company",
        industry: "Information Technology / AI Education & Consulting",
        cinNumber: "U85499TN2024PTC175103",
        incorporationDate: "29th November 2024",
        companyStatus: "Active",
        website: "www.digidaratechnologies.com",
        isoCertified: "Yes",

        address1: "No. 8, Periyasamy Tower, 2nd Floor",
        address2: "Chathram Bus Stand, 31 Kaliyamman Kovil Street",
        city: "Trichy",
        state: "Tamil Nadu",
        pincode: "620002",
        country: "India",

        phone: "+91 9500406945",
        whatsapp: "+91 9500406945",
        email: "senthilsprd@gmail.com",

        facebook: "https://www.facebook.com/DigidaraTechnologies/",
        instagram: "https://www.instagram.com/digidara.ai/",
        linkedin: "https://www.linkedin.com/company/104865843/",
        twitter: "https://x.com/digiDARA_Tech",
        youtube: "https://www.youtube.com/@DigiDARATechnologies",

        mission: "To bridge the global AI knowledge gap by delivering\nhands-on Artificial Intelligence training, AI development,\nand consulting services. We empower students, educators,\nprofessionals, and businesses to thrive in an AI-powered\nworld through real-world projects, career-aligned learning,\nand AI-driven business solutions.",
        vision: "To become a global leader in AI education, AI development,\nand consulting — driving the future of work and innovation.\nWe aim to make Trichy a hub for AI excellence, shaping\ndigital leaders who create real-world impact.",

        authorizedCapital: "₹ 15,00,000",
        paidUpCapital: "₹ 1,00,000",
        nicCode: "85 (Education)",
        financialYear: "April – March",

        orgId: "DDTP001",
        payrollCurrency: "INR (₹)",
        payrollCycle: "Monthly",
        payrollProcDate: "25th of every month",
        salaryDisbursementDay: "Last working day of month",
        workWeek: "Monday – Saturday",
        workingHours: "8 Hours",
        probationPeriod: "3 Months",
        noticePeriod: "30 Days",
        leaveYearStart: "January",

        primaryColor: "#00BCD4",
        secondaryColor: "#0F1F38",
        fontStyle: "Poppins / Inter",
    });

    const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
        setData({ ...data, [e.target.name]: e.target.value });
    };

    const handleSave = () => {
        setIsEditing(false);
        // In a real app, API call goes here
    };

    const Field = ({ label, value, name, badge = false, badgeColor = "blue", type = "text" }: any) => (
        <div className="min-w-0 max-w-full space-y-2.5 group transition-all">
            <p className="max-w-full text-xs font-bold uppercase tracking-[0.12em] text-[#64748B] ml-1 group-hover:text-[#2563EB] transition-colors [overflow-wrap:anywhere]">{label}</p>
            {isEditing ? (
                <Input name={name} value={value} onChange={handleChange} className="w-full min-w-0 max-w-full bg-white text-[#0F172A] border-[#E2E8F0] focus:border-[#2563EB] h-12 rounded-xl font-semibold shadow-sm text-sm px-4" type={type} />
            ) : badge ? (
                <Badge className={`max-w-full whitespace-normal rounded-lg px-3 py-1.5 text-xs font-bold uppercase tracking-wider border transition-all [overflow-wrap:anywhere] ${badgeColor === 'green' ? 'bg-emerald-50 text-emerald-700 border-emerald-100 hover:bg-emerald-100' : 'bg-blue-50 text-blue-700 border-blue-100 hover:bg-blue-100'}`}>
                    {value}
                </Badge>
            ) : (
                <p className="min-w-0 max-w-full text-base font-bold text-[#0F172A] tracking-tight ml-1 leading-snug [overflow-wrap:anywhere]">{value}</p>
            )}
        </div>
    );

    return (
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
                            <Button variant="ghost" onClick={() => setIsEditing(false)} className="company-profile-action rounded-xl text-[#64748B] hover:text-[#0F172A] hover:bg-slate-50 h-12 px-6 font-bold text-xs uppercase tracking-widest border border-slate-200">Cancel</Button>
                            <Button onClick={handleSave} className="company-profile-action rounded-xl bg-blue-600 text-white hover:bg-blue-700 h-12 px-6 font-bold text-xs uppercase tracking-widest shadow-xl shadow-blue-600/30 transition-all active:scale-95">Save Changes</Button>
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
                                ].filter((social) => social.href.trim()).map((social) => (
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
                                <Textarea name="mission" value={data.mission} onChange={handleChange} className="min-h-[160px] bg-white text-[#0F172A] border-[#E2E8F0] rounded-xl p-4 font-semibold text-sm leading-relaxed focus:border-blue-600" />
                            ) : (
                                <p className="text-[#475569] leading-relaxed text-center font-semibold text-sm sm:text-base italic tracking-tight">"{data.mission}"</p>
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
                                <Textarea name="vision" value={data.vision} onChange={handleChange} className="min-h-[160px] bg-white text-[#0F172A] border-[#E2E8F0] rounded-xl p-4 font-semibold text-sm leading-relaxed focus:border-emerald-600" />
                            ) : (
                                <p className="text-[#475569] leading-relaxed text-center font-semibold text-sm sm:text-base italic tracking-tight">"{data.vision}"</p>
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
                                    <AvatarFallback className="bg-gradient-to-br from-blue-600 to-blue-900 text-white font-black text-2xl md:text-3xl uppercase">RS</AvatarFallback>
                                </Avatar>
                                <div className="relative z-10 text-center lg:text-left min-w-0 flex-1">
                                    <h3 className="font-black text-xl sm:text-2xl text-[#0F172A] uppercase tracking-tighter mb-2 break-words leading-tight">Senthil Rajamarthandan</h3>
                                    <p className="font-black text-blue-600 flex items-center justify-center lg:justify-start gap-2 mt-3 text-xs sm:text-sm uppercase tracking-[0.15em] bg-blue-50 w-fit mx-auto lg:mx-0 px-4 py-2 rounded-full"><Briefcase className="h-4 w-4" /> MD & Founder</p>
                                    <p className="text-sm text-slate-500 mt-4 font-bold uppercase tracking-widest opacity-80 leading-relaxed max-w-xl">27+ Years of pioneering expertise in International IT Delivery & AI Education.</p>
                                </div>
                            </div>

                            {/* Professional Biography Section */}
                            <div className="mt-6 pt-6 border-t border-slate-200">
                                <h4 className="text-sm font-bold text-[#0F172A] uppercase tracking-widest mb-3 flex items-center gap-2">
                                    <span className="w-1.5 h-1.5 bg-blue-600 rounded-full"></span>
                                    Professional Biography
                                </h4>
                                <p className="text-sm text-slate-600 leading-relaxed">
                                    Senthil Rajamarthandan is a visionary AI Transformation Leader with over 27 years of comprehensive experience in the global IT industry. As the Managing Director and Founder of DigiDARA Technologies, he leads the company's mission to bridge the AI knowledge gap through innovative training programs, AI development services, and strategic consulting engagements.
                                </p>
                                <p className="text-sm text-slate-600 leading-relaxed mt-3">
                                    With a proven track record spanning multiple countries and industries, He has successfully spearheaded numerous digital transformation initiatives, helping organizations harness the power of emerging technologies including Artificial Intelligence, Machine Learning, and Cloud Computing to drive business growth and operational excellence.
                                </p>
                                <p className="text-sm text-slate-600 leading-relaxed mt-3">
                                    His expertise extends across IT service delivery, education technology, AI consulting, and talent development. He is passionate about creating accessible, practical AI education that empowers professionals and businesses to thrive in an increasingly AI-driven world.
                                </p>
                            </div>

                            {/* Expertise Areas */}
                            <div className="mt-6 pt-6 border-t border-slate-200">
                                <h4 className="text-sm font-bold text-[#0F172A] uppercase tracking-widest mb-3 flex items-center gap-2">
                                    <span className="w-1.5 h-1.5 bg-blue-600 rounded-full"></span>
                                    Area of Expertise
                                </h4>
                                <div className="flex flex-wrap gap-2">
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">AI & ML Strategy</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">Digital Transformation</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">IT Service Delivery</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">Cloud Architecture</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">EdTech Innovation</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">Team Leadership</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">Business Consulting</Badge>
                                    <Badge className="bg-blue-50 text-blue-700 border-blue-200 px-3 py-1.5 text-xs font-bold uppercase tracking-wide">Technology Training</Badge>
                                </div>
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
                            {IMPACT_METRICS.map((item) => (
                                <div key={item.label} className={cn(
                                    "flex min-h-[220px] w-full min-w-0 flex-col items-center justify-center overflow-hidden rounded-2xl border bg-white p-5 text-center transition-all duration-500 hover:-translate-y-2 hover:shadow-2xl sm:w-[calc(50%-0.75rem)] sm:p-6 md:w-[calc(33.333%-1rem)] xl:w-[calc(20%-1.6rem)] group",
                                    item.border
                                )}>
                                    <div className={cn("shrink-0 p-3.5 rounded-xl shadow-sm flex items-center justify-center mb-5 group-hover:rotate-[15deg] transition-all duration-500", item.bg)}>
                                        <item.icon className={cn("h-6 w-6", item.color)} />
                                    </div>
                                    <p className="max-w-full text-2xl sm:text-3xl font-black text-[#0F172A] tracking-tighter mb-3 break-words">{item.value}</p>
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
                            <div className="space-y-3">
                                <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg">
                                    <Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-slate-600">Founded DigiDARA Technologies with a vision to democratize AI education globally</p>
                                </div>
                                <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg">
                                    <Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-slate-600">Led international IT delivery operations across 15+ countries</p>
                                </div>
                                <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg">
                                    <Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-slate-600">Successfully delivered 500+ technology projects for diverse clients</p>
                                </div>
                                <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg">
                                    <Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-slate-600">Trained and mentored 10,000+ professionals in AI and emerging technologies</p>
                                </div>
                                <div className="flex items-start gap-3 p-3 bg-slate-50 rounded-lg">
                                    <Trophy className="h-4 w-4 text-amber-500 shrink-0 mt-0.5" />
                                    <p className="text-sm text-slate-600">Established global hubs for AI education and consulting services</p>
                                </div>
                                                        </div>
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
    );
}
