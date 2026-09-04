import { Link } from "wouter";
import { ArrowLeft, ShieldCheck, Lock, Eye, FileText, Globe, CheckCircle2 } from "lucide-react";
import { motion } from "framer-motion";
import { useEffect } from "react";

export default function PrivacyPolicy() {
    useEffect(() => {
        document.title = "Privacy Policy | DigiDARA People";
        window.scrollTo(0, 0);
    }, []);

    const sections = [
        {
            icon: <ShieldCheck className="w-6 h-6 text-indigo-500" />,
            title: "Data Protection Commitment",
            content: "At DigiDARA Technologies, we treat your data as our own. We employ bank-grade encryption and strictly adhere to global standards like GDPR and SOC2 to ensure your organizational information remains confidential and secure."
        },
        {
            icon: <Eye className="w-6 h-6 text-indigo-500" />,
            title: "Information We Collect",
            content: "We collect only what is necessary to provide our services: organizational profiles, employee metadata, payroll configurations, and usage logs. We never sell your data to third parties."
        },
        {
            icon: <Lock className="w-6 h-6 text-indigo-500" />,
            title: "Security Infrastructure",
            content: "Our infrastructure is hosted on secure, isolated cloud instances. All data at rest is encrypted using AES-256, and data in transit is protected via TLS 1.3 protocols."
        },
        {
            icon: <Globe className="w-6 h-6 text-indigo-500" />,
            title: "International Data Transfers",
            content: "As a global platform, we may process data in multiple jurisdictions. Regardless of location, we maintain consistent protection levels matching the highest international standards."
        }
    ];

    return (
        <div className="min-h-screen bg-[#FDFDFD] text-[#1A1A1A] font-sans selection:bg-indigo-600 selection:text-white">
            {/* Top Navigation */}
            <nav className="fixed top-0 left-0 right-0 z-[100] bg-white/70 backdrop-blur-2xl border-b border-stone-100 h-24">
                <div className="max-w-7xl mx-auto h-full px-6 flex items-center justify-between">
                        <Link href="/" className="flex items-center gap-4 cursor-pointer group outline-none">
                             <img src="/DD%20logo.jpg" alt="DigiDARA" className="w-12 h-12 object-contain" />
                            <span className="font-serif font-black text-4xl tracking-tighter text-stone-900 uppercase">
                            DigiDARA <span className="text-indigo-600">People</span>
                        </span>
                    </Link>
                    <Link href="/" className="flex items-center gap-2 text-sm font-black text-stone-600 hover:text-indigo-600 transition-colors uppercase tracking-widest">
                        <ArrowLeft className="w-4 h-4" />
                        Back to Home
                    </Link>
                </div>
            </nav>

            <main className="pt-48 pb-32 px-6 max-w-4xl mx-auto">
                <motion.div
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.8 }}
                >
                    <h1 className="text-6xl md:text-8xl font-serif font-black tracking-tighter text-stone-900 leading-[0.85] mb-8">
                        Privacy <br /><span className="text-indigo-600">Policy</span>
                    </h1>
                    <p className="text-stone-400 font-bold uppercase text-xs tracking-[0.4em] mb-16">Last Updated: April 15, 2026</p>

                    <div className="prose prose-lg prose-stone max-w-none">
                        <p className="text-xl text-stone-600 font-semibold leading-relaxed mb-16">
                            This Privacy Policy describes how DigiDARA Technologies Inc. ("we", "us", or "our") collects, uses, and shares your personal information when you use the DigiDARA People platform.
                        </p>

                        <div className="grid gap-12 mb-20">
                            {sections.map((section, idx) => (
                                <motion.div 
                                    key={idx}
                                    initial={{ opacity: 0, x: -20 }}
                                    whileInView={{ opacity: 1, x: 0 }}
                                    viewport={{ once: true }}
                                    transition={{ delay: idx * 0.1 }}
                                    className="p-10 bg-white border border-stone-100 rounded-[2.5rem] shadow-xl shadow-indigo-50/50"
                                >
                                    <div className="flex items-center gap-6 mb-6">
                                        <div className="w-14 h-14 bg-indigo-50 rounded-2xl flex items-center justify-center">
                                            {section.icon}
                                        </div>
                                        <h3 className="text-2xl font-serif font-black text-stone-900">{section.title}</h3>
                                    </div>
                                    <p className="text-stone-500 font-medium leading-relaxed">
                                        {section.content}
                                    </p>
                                </motion.div>
                            ))}
                        </div>

                        <div className="bg-stone-900 rounded-[3rem] p-12 text-white overflow-hidden relative group">
                            <div className="absolute top-0 right-0 w-64 h-64 bg-indigo-600/20 blur-[100px] rounded-full translate-x-1/2 -translate-y-1/2"></div>
                            <h2 className="text-4xl font-serif font-black mb-8 relative z-10">Your Rights</h2>
                            <ul className="space-y-6 relative z-10">
                                {[
                                    "Right to access and export your data",
                                    "Right to rectification of inaccurate information",
                                    "Right to erasure (the 'right to be forgotten')",
                                    "Right to restrict or object to processing"
                                ].map((right, i) => (
                                    <li key={i} className="flex items-center gap-4 text-stone-400 font-bold tracking-tight">
                                        <CheckCircle2 className="w-6 h-6 text-indigo-400 flex-shrink-0" />
                                        {right}
                                    </li>
                                ))}
                            </ul>
                        </div>
                    </div>
                </motion.div>
            </main>

            {/* Simple Footer */}
            <footer className="py-20 border-t border-stone-100 bg-stone-50 text-center">
                <div className="max-w-7xl mx-auto px-6">
                    <p className="text-stone-400 font-bold uppercase text-[10px] tracking-widest">
                        © 2026 DigiDARA Technologies Inc. • Built for the World's Best Teams
                    </p>
                </div>
            </footer>
        </div>
    );
}
