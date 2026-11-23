import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Mail, Phone, MapPin, Globe, Clock, MessageSquare, Info, ShieldAlert } from "lucide-react";
import { Layout } from "@/components/layout";

export default function HelpSupport() {
    return (
        <Layout>
            <div className="space-y-6 pb-12">
                <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center">
                    <div>
                        <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Help & Support</h1>
                        <p className="text-slate-500 mt-1 text-xs font-medium">
                            Get in touch with human resources or technical support teams for assistance.
                        </p>
                    </div>
                </div>

                <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
                    {/* Contact Information */}
                    <Card className="col-span-1 xl:col-span-2 border-slate-200/90 bg-white shadow-xs rounded-xl overflow-hidden">
                        <CardHeader className="bg-slate-50/60 border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2.5">
                                <span className="p-1.5 bg-blue-50 text-blue-600 rounded-lg border border-blue-100"><Info className="h-4 w-4" /></span>
                                Contact Information
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5 sm:p-6">
                            <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">

                                <div className="flex items-start gap-3.5">
                                    <div className="h-10 w-10 rounded-lg bg-blue-50 border border-blue-100 flex items-center justify-center shrink-0 text-blue-600">
                                        <MapPin className="h-5 w-5" />
                                    </div>
                                    <div>
                                        <p className="text-xs font-semibold text-slate-500 mb-1">Corporate Office</p>
                                        <p className="text-xs font-medium text-slate-800 leading-relaxed">
                                            Periyasamy Tower, Teppakulam,<br />
                                            Tiruchirappalli, Tamil Nadu<br />
                                            India 620002.
                                        </p>
                                    </div>
                                </div>

                                <div className="flex items-start gap-3.5">
                                    <div className="h-10 w-10 rounded-lg bg-emerald-50 border border-emerald-100 flex items-center justify-center shrink-0 text-emerald-600">
                                        <Phone className="h-5 w-5" />
                                    </div>
                                    <div>
                                        <p className="text-xs font-semibold text-slate-500 mb-1">Direct Phone</p>
                                        <p className="text-xs font-semibold text-slate-900">+91 95004 06945</p>
                                        <Button variant="ghost" size="sm" className="!p-0 !h-auto text-blue-600 hover:text-blue-700 hover:bg-transparent text-xs font-medium mt-1.5" onClick={() => window.open('https://api.whatsapp.com/send/?phone=919500406945', '_blank')}>
                                            Chat on WhatsApp →
                                        </Button>
                                    </div>
                                </div>

                                <div className="flex items-start gap-3.5">
                                    <div className="h-10 w-10 rounded-lg bg-purple-50 border border-purple-100 flex items-center justify-center shrink-0 text-purple-600">
                                        <Globe className="h-5 w-5" />
                                    </div>
                                    <div>
                                        <p className="text-xs font-semibold text-slate-500 mb-1">Corporate Portal</p>
                                        <a href="https://www.digidaratechnologies.com/" target="_blank" rel="noopener noreferrer" className="text-xs font-medium text-blue-600 hover:underline">
                                            digidaratechnologies.com
                                        </a>
                                    </div>
                                </div>

                                <div className="flex items-start gap-3.5">
                                    <div className="h-10 w-10 rounded-lg bg-amber-50 border border-amber-100 flex items-center justify-center shrink-0 text-amber-600">
                                        <Mail className="h-5 w-5" />
                                    </div>
                                    <div>
                                        <p className="text-xs font-semibold text-slate-500 mb-1">Support Email</p>
                                        <a href="mailto:info@digidaratechnologies.com" className="text-xs font-medium text-blue-600 hover:underline">
                                            info@digidaratechnologies.com
                                        </a>
                                    </div>
                                </div>

                            </div>
                        </CardContent>
                    </Card>

                    {/* Business Hours */}
                    <Card className="col-span-1 border-slate-200/90 bg-white shadow-xs rounded-xl overflow-hidden">
                        <CardHeader className="bg-slate-50/60 border-b border-slate-200/80 p-4 sm:p-5">
                            <CardTitle className="text-base font-bold text-slate-900 flex items-center gap-2.5">
                                <span className="p-1.5 bg-blue-50 text-blue-600 rounded-lg border border-blue-100"><Clock className="h-4 w-4" /></span>
                                Support Availability
                            </CardTitle>
                        </CardHeader>
                        <CardContent className="p-5">
                            <ul className="space-y-3 text-xs">
                                <li className="flex justify-between items-center text-slate-600">
                                    <span className="font-medium">Monday – Saturday</span>
                                    <span className="text-slate-900 font-semibold tabular-nums">09:30 – 19:30 IST</span>
                                </li>
                                <li className="flex justify-between items-center text-slate-600">
                                    <span className="font-medium">Sunday</span>
                                    <span className="text-rose-600 font-semibold">Closed</span>
                                </li>
                            </ul>

                            <div className="mt-6 pt-5 border-t border-slate-100">
                                <p className="text-xs text-slate-500 leading-relaxed mb-4">
                                    For urgent internal escalation, notify your department manager directly before opening a ticket.
                                </p>
                                <Button className="w-full h-9 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg shadow-xs" onClick={() => window.open('https://www.digidaratechnologies.com/contact', '_blank')}>
                                    <MessageSquare className="h-3.5 w-3.5 mr-1.5" />
                                    Open Support Ticket
                                </Button>
                            </div>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </Layout>
    );
}