import { Link } from "wouter";
import { ArrowLeft, BookOpen, Scale, CreditCard, AlertCircle, CheckCircle2, ShieldAlert } from "lucide-react";
import { motion } from "framer-motion";
import { useEffect } from "react";

export default function TermsOfService() {
    useEffect(() => {
        document.title = "Terms of Service | DigiDARA People";
        window.scrollTo(0, 0);
    }, []);

    const sections = [
        {
            icon: <BookOpen className="w-6 h-6 text-indigo-500" />,
            title: "Acceptance of Terms",
            content: "By accessing or using DigiDARA People, you agree to be bound by these Terms of Service and all applicable laws and regulations. If you do not agree with any of these terms, you are prohibited from using this site."
        },
        {
            icon: <Scale className="w-6 h-6 text-indigo-500" />,
            title: "Licensing & Use",
            content: "We grant you a non-exclusive, non-transferable, limited license to use the platform for your organization's human resource management and payroll operations, subject to your subscription tier."
        },
        {
            icon: <CreditCard className="w-6 h-6 text-indigo-500" />,
            title: "Subscription & Payments",
            content: "Service levels are billed based on the number of active employees and selected modules. Payments are due in advance on a monthly or annual basis as specified in your service agreement."
        },
        {
            icon: <ShieldAlert className="w-6 h-6 text-indigo-500" />,
            title: "Limitation of Liability",
            content: "DigiDARA Technologies shall not be held liable for any damages arising out of the use or inability to use the materials on our platform, including but not limited to loss of data or profit."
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
                        Terms of <br /><span className="text-indigo-600">Service</span>
                    </h1>
                    <p className="text-stone-400 font-bold uppercase text-xs tracking-[0.4em] mb-16">Last Updated: April 15, 2026</p>

                    <div className="prose prose-lg prose-stone max-w-none">
                        <p className="text-xl text-stone-600 font-semibold leading-relaxed mb-16">
                            These terms govern your use of the DigiDARA People platform and its associated services.
                        </p>

                        <div className="grid gap-12 mb-20">
                            {sections.map((section, idx) => (
                                <motion.div 
                                    key={idx}
                                    initial={{ opacity: 0, x: -20 }}
                                    whileInView={{ opacity: 1, x: 0 }}
                                    viewport={{ once: true }}
                                    transition={{ delay: idx * 0.1 }}
                                    className="p-10 bg-[#FAFAFA] border border-stone-100 rounded-[2.5rem] hover:bg-white hover:shadow-2xl hover:shadow-indigo-100 transition-all duration-500"
                                >
                                    <div className="flex items-center gap-6 mb-6">
                                        <div className="w-14 h-14 bg-white shadow-lg rounded-2xl flex items-center justify-center">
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

                        <div className="bg-white border-2 border-dashed border-stone-200 rounded-[3rem] p-12 text-center group">
                            <AlertCircle className="w-16 h-16 text-indigo-600 mx-auto mb-8" />
                            <h2 className="text-4xl font-serif font-black mb-6 text-stone-900">Questions?</h2>
                            <p className="text-xl text-stone-500 font-bold mb-10 max-w-md mx-auto">
                                If you have any questions about these terms, please contact our legal department.
                            </p>
                            <a href="mailto:support@digidaratechnologies.com" className="text-indigo-600 font-black uppercase tracking-widest border-b-4 border-indigo-600 pb-1 hover:text-indigo-700 transition-colors">
                                support@digidaratechnologies.com
                            </a>
                        </div>
                    </div>
                </motion.div>
            </main>

            {/* Simple Footer */}
            <footer className="py-20 border-t border-stone-100 bg-stone-50 text-center">
                <div className="max-w-7xl mx-auto px-6">
                    <p className="text-stone-400 font-bold uppercase text-[10px] tracking-widest">
                        © 2026 DigiDARA Technologies Inc. • Engineered for Excellence
                    </p>
                </div>
            </footer>
        </div>
    );
}
