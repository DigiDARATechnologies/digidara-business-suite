import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Mail, Phone, MapPin, Globe, Clock, MessageSquare, Info, ShieldAlert } from "lucide-react";

import { Layout } from "@/components/layout";

export default function HelpSupport() {
    return (
        <Layout>
            <div className="min-w-0 space-y-8 animate-in fade-in duration-500">
                <div className="flex min-w-0 justify-between items-center mb-10">
                    <div className="min-w-0">
                        <h2 className="text-3xl sm:text-4xl font-black font-display tracking-tight text-[#1F2937] capitalize [overflow-wrap:anywhere]">Help & Support</h2>
                        <p className="text-[#6B7280] mt-2 text-sm font-semibold tracking-wide">
                            Get in touch with our HR and technical support teams for assistance.
                        </p>
                    </div>
                </div>

                <div className="grid min-w-0 grid-cols-1 xl:grid-cols-3 gap-6">
                    {/* Contact Information */}
                    <Card className="min-w-0 col-span-1 xl:col-span-2 border-[#E5E7EB] bg-white shadow-sm rounded-3xl overflow-hidden">
                        <CardHeader className="bg-[#F3F4F6] border-b border-[#E5E7EB] p-5 sm:p-8">
                            <CardTitle className="min-w-0 text-lg sm:text-xl font-bold text-[#1F2937] flex items-center gap-3 sm:gap-4 capitalize tracking-wide font-display [overflow-wrap:anywhere]">
                                <span className="shrink-0 p-3 bg-[#3B82F6]/10 rounded-xl border border-[#3B82F6]/20"><Info className="h-6 w-6 text-[#3B82F6]" /></span>
                                Contact Information
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="min-w-0 p-5 sm:p-6 lg:p-8 2xl:p-10">
                            <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-6 gap-y-8 2xl:gap-10">

                                <div className="grid min-w-0 grid-cols-[3rem_minmax(0,1fr)] items-start gap-4 sm:gap-5">
                                    <div className="h-12 w-12 rounded-2xl bg-[#F8F6F1] border border-[#E5E7EB] flex items-center justify-center shrink-0">
                                        <MapPin className="h-6 w-6 text-[#3B82F6]" />
                                    </div>
                                    <div className="min-w-0">
                                        <p className="text-xs font-bold uppercase tracking-wider text-[#6B7280] mb-2 opacity-80">Office Address</p>
                                        <p className="max-w-full text-sm font-bold text-[#1F2937] leading-relaxed [overflow-wrap:anywhere]">
                                            Periyasamy Tower, Teppakulam,<br />
                                            Tiruchirappalli, Tamil Nadu<br />
                                            India 620002.
                                        </p>
                                    </div>
                                </div>

                                <div className="grid min-w-0 grid-cols-[3rem_minmax(0,1fr)] items-start gap-4 sm:gap-5">
                                    <div className="h-12 w-12 rounded-2xl bg-[#F8F6F1] border border-[#E5E7EB] flex items-center justify-center shrink-0">
                                        <Phone className="h-6 w-6 text-[#3B82F6]" />
                                    </div>
                                    <div className="min-w-0">
                                        <p className="text-xs font-bold uppercase tracking-wider text-[#6B7280] mb-2 opacity-80">Phone Number</p>
                                        <p className="max-w-full text-sm font-bold text-[#1F2937] whitespace-nowrap">+91 95004 06945</p>
                                        <Button variant="ghost" className="!p-0 !h-auto min-w-0 max-w-full justify-start text-left whitespace-normal font-bold text-[#3B82F6] mt-2 hover:bg-transparent text-xs" onClick={() => window.open('https://api.whatsapp.com/send/?phone=919500406945', '_blank')}>
                                            Message on WhatsApp →
                                        </Button>
                                    </div>
                                </div>

                                <div className="grid min-w-0 grid-cols-[3rem_minmax(0,1fr)] items-start gap-4 sm:gap-5">
                                    <div className="h-12 w-12 rounded-2xl bg-[#F8F6F1] border border-[#E5E7EB] flex items-center justify-center shrink-0">
                                        <Globe className="h-6 w-6 text-[#3B82F6]" />
                                    </div>
                                    <div className="min-w-0">
                                        <p className="text-xs font-bold uppercase tracking-wider text-[#6B7280] mb-2 opacity-80">Website</p>
                                        <a href="https://www.digidaratechnologies.com/" target="_blank" rel="noopener noreferrer" className="block min-w-0 max-w-full text-sm font-bold text-[#1F2937] hover:text-[#3B82F6] transition-colors [overflow-wrap:anywhere]">
                                            digidaratechnologies.com
                                        </a>
                                    </div>
                                </div>

                                <div className="grid min-w-0 grid-cols-[3rem_minmax(0,1fr)] items-start gap-4 sm:gap-5">
                                    <div className="h-12 w-12 rounded-2xl bg-[#F8F6F1] border border-[#E5E7EB] flex items-center justify-center shrink-0">
                                        <Mail className="h-6 w-6 text-[#3B82F6]" />
                                    </div>
                                    <div className="min-w-0">
                                        <p className="text-xs font-bold uppercase tracking-wider text-[#6B7280] mb-2 opacity-80">Email Address</p>
                                        <a href="mailto:info@digidaratechnologies.com" className="block min-w-0 max-w-full text-sm font-bold text-[#1F2937] hover:text-[#3B82F6] transition-colors [overflow-wrap:anywhere]">
                                            info@digidaratechnologies.com
                                        </a>
                                    </div>
                                </div>

                            </div>
                        </CardContent>
                    </Card>

                    {/* Business Hours */}
                    <Card className="col-span-1 border-[#E5E7EB] bg-white shadow-sm rounded-3xl overflow-hidden">
                        <CardHeader className="bg-[#F3F4F6] border-b border-[#E5E7EB] p-8">
                            <CardTitle className="text-xl font-bold text-[#1F2937] flex items-center gap-4 capitalize tracking-wide font-display">
                                <span className="p-3 bg-[#3B82F6]/10 rounded-xl border border-[#3B82F6]/20"><Clock className="h-6 w-6 text-[#3B82F6]" /></span>
                                Business Hours
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-8">
                            <ul className="space-y-4 text-xs font-bold uppercase tracking-wider">
                                <li className="flex justify-between items-center text-[#6B7280]">
                                    <span>Mon - Sat</span>
                                    <span className="text-[#1F2937] font-black">09:30 - 19:30</span>
                                </li>
                                <li className="flex justify-between items-center text-[#6B7280]">
                                    <span>Sun</span>
                                    <span className="text-[#EF4444] font-bold opacity-80">Closed</span>
                                </li>
                            </ul>

                            <div className="mt-10 pt-8 border-t border-[#E5E7EB]">
                                <p className="text-xs text-[#6B7280] font-medium leading-relaxed mb-6">
                                    For immediate HR-related queries, please contact your reporting manager before reaching out to support.
                                </p>
                                <Button className="w-full h-12 bg-[#3B82F6] hover:bg-[#2563EB] text-white font-bold tracking-wide rounded-xl shadow-md" onClick={() => window.open('https://www.digidaratechnologies.com/contact', '_blank')}>
                                    <MessageSquare className="h-4 w-4 mr-2" />
                                    Contact Support
                                </Button>
                            </div>
                        </CardContent>
                    </Card>
                </div>

            </div>
        </Layout>
    );
}
