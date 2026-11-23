import { useState, useEffect } from "react";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { useToast } from "@/hooks/use-toast";
import { Link } from "wouter";
import {
  Users,
  Clock,
  FileText,
  CalendarCheck,
  BarChart3,
  Shield,
  Zap,
  ArrowRight,
  Phone,
  Mail,
  Bot,
  UserCheck,
  Building2,
  CheckCircle2,
  Lock,
  Layers,
  Sparkles,
  UserRound
} from "lucide-react";

export default function Home() {
  const { toast } = useToast();
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState({
    name: "",
    email: "",
    phone: "",
    company: "",
    message: ""
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.email.trim() || !formData.phone.trim()) return;

    setLoading(true);
    try {
      const res = await fetch("/api/contact", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData)
      });
      const data = await res.json();

      if (data.success) {
        toast({
          title: "Inquiry Received",
          description: "Our enterprise solutions team will contact you shortly.",
        });
        setFormData({ name: "", email: "", phone: "", company: "", message: "" });
      } else {
        throw new Error(data.error || "Failed to send inquiry");
      }
    } catch (err: any) {
      toast({
        title: "Submission Error",
        description: err.message,
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = "DigiDARA People | Enterprise Workforce & HR Management Platform";
  }, []);

  const modules = [
    {
      icon: Users,
      badge: "Core HR",
      title: "Employee Directory & Records",
      description: "Centralized employee profiles with emergency contacts, department allocations, credentials, and digital document storage.",
      features: ["Digital Onboarding", "Role-Based Access Control", "Document Management"]
    },
    {
      icon: Clock,
      badge: "Time & Attendance",
      title: "Biometric & Geofenced Attendance",
      description: "Real-time attendance logs synchronized with HikCentral hardware, mobile GPS verification, and automated overtime calculations.",
      features: ["Hardware Biometric Sync", "Shift Management", "Timesheet Verification"]
    },
    {
      icon: FileText,
      badge: "Payroll Engine",
      title: "Automated Payroll & Salary Runs",
      description: "Multi-tiered compensation processing with automatic statutory deductions, allowance handling, and instant PDF payslips.",
      features: ["One-Click Payroll Run", "Salary History Archive", "Statutory Compliance"]
    },
    {
      icon: CalendarCheck,
      badge: "Workflows",
      title: "Leave Management & Approvals",
      description: "Custom approval chains for casual, sick, and earned leaves with real-time balance calculations and manager notifications.",
      features: ["Multi-Level Approvals", "Company Holiday Calendars", "Real-time Balances"]
    },
    {
      icon: Bot,
      badge: "AI Powered",
      title: "AI HR Copilot & Assistant",
      description: "Interactive natural language assistant for instant company policy answers, attendance explanations, and manager summaries.",
      features: ["24/7 Employee Support", "Policy Intelligence", "Executive Briefings"]
    },
    {
      icon: Shield,
      badge: "Governance",
      title: "Security & Multi-Tenant Architecture",
      description: "Built for scaling organizations with granular permission levels, tenant data isolation, and comprehensive audit trails.",
      features: ["256-bit Data Encryption", "Audit Event Logs", "Enterprise SSO"]
    }
  ];

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900 font-sans">
      <Navbar />

      {/* Hero Section */}
      <section className="relative pt-32 pb-20 md:pt-40 md:pb-28 border-b border-slate-200/80 bg-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-3xl mx-auto text-center">
            {/* Pill */}
            <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-blue-50 border border-blue-200/80 text-blue-700 text-xs font-semibold mb-6">
              <span className="h-1.5 w-1.5 rounded-full bg-blue-600 animate-pulse" />
              Enterprise Workforce & HR Platform
            </div>

            {/* Main Headline */}
            <h1 className="text-4xl sm:text-5xl md:text-6xl font-bold tracking-tight text-slate-900 font-display leading-[1.12]">
              The Modern Workforce Operating System
            </h1>

            {/* Subheading */}
            <p className="mt-6 text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl mx-auto font-normal">
              Unify employee records, automated biometric attendance, one-click payroll runs, and intelligent approval workflows in a single, secure platform.
            </p>

            {/* Primary Action Buttons */}
            <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
              <Link
                href="/admin/login"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-11 px-6 rounded-lg bg-blue-600 hover:bg-blue-700 text-white font-semibold text-xs shadow-xs transition-colors"
              >
                Admin Sign In
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/employee/login"
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-11 px-6 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 font-semibold text-xs shadow-xs transition-colors"
              >
                <UserCheck className="h-4 w-4 text-slate-500" />
                Employee Portal
              </Link>
              <button
                type="button"
                onClick={() => document.getElementById("contact-section")?.scrollIntoView({ behavior: "smooth" })}
                className="w-full sm:w-auto inline-flex items-center justify-center gap-2 h-11 px-6 rounded-lg text-slate-600 hover:text-slate-900 text-xs font-semibold hover:bg-slate-100 transition-colors"
              >
                Schedule Demo
              </button>
            </div>

            {/* Social Proof */}
            <div className="mt-8 flex items-center justify-center gap-3 text-xs text-slate-500">
              <div className="flex -space-x-2">
                {[1, 2, 3, 4].map((i) => (
                  <div key={i} className="h-7 w-7 rounded-full bg-blue-50 border-2 border-white flex items-center justify-center text-blue-600">
                    <UserRound className="h-3.5 w-3.5" />
                  </div>
                ))}
              </div>
              <span className="font-semibold text-slate-800">Trusted by 500+ HR Leaders</span>
            </div>

            {/* Metrics Trust Row */}
            <div className="mt-14 pt-10 border-t border-slate-100 grid grid-cols-2 md:grid-cols-4 gap-6 text-left">
              <div>
                <div className="text-2xl font-bold text-slate-900 font-display">99.98%</div>
                <div className="text-xs text-slate-500 mt-0.5">High-Availability Uptime</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-slate-900 font-display">10,000+</div>
                <div className="text-xs text-slate-500 mt-0.5">Active Workforce Records</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-slate-900 font-display">3x Faster</div>
                <div className="text-xs text-slate-500 mt-0.5">Payroll Run Execution</div>
              </div>
              <div>
                <div className="text-2xl font-bold text-slate-900 font-display">100%</div>
                <div className="text-xs text-slate-500 mt-0.5">Statutory & Audit Ready</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Core Platform Modules Bento Grid */}
      <section id="features" className="py-20 md:py-28 bg-[#F8FAFC]">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl mx-auto text-center mb-16">
            <span className="text-xs font-semibold uppercase tracking-wider text-blue-600">Enterprise Modules</span>
            <h2 className="text-3xl font-bold tracking-tight text-slate-900 font-display mt-2 sm:text-4xl">
              Engineered for Complete Workforce Operations
            </h2>
            <p className="text-slate-500 text-sm mt-3 leading-relaxed">
              Every department, process, and employee workflow tightly coordinated in one secure environment.
            </p>
          </div>

          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {modules.map((mod) => (
              <div
                key={mod.title}
                className="rounded-xl border border-slate-200 bg-white p-7 shadow-xs hover:border-slate-300 hover:shadow-md transition-all duration-200 flex flex-col justify-between"
              >
                <div>
                  <div className="flex items-center justify-between mb-4">
                    <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center border border-blue-100">
                      <mod.icon className="h-5 w-5" />
                    </div>
                    <span className="text-[11px] font-semibold text-slate-500 uppercase tracking-wider bg-slate-100 px-2.5 py-0.5 rounded-full">
                      {mod.badge}
                    </span>
                  </div>
                  <h3 className="text-lg font-bold text-slate-900 tracking-tight mb-2">
                    {mod.title}
                  </h3>
                  <p className="text-xs text-slate-500 leading-relaxed mb-6">
                    {mod.description}
                  </p>
                </div>
                <div className="border-t border-slate-100 pt-4 space-y-2">
                  {mod.features.map((feat) => (
                    <div key={feat} className="flex items-center gap-2 text-xs font-medium text-slate-600">
                      <CheckCircle2 className="h-3.5 w-3.5 text-blue-600 shrink-0" />
                      <span>{feat}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Security & Reliability Section */}
      <section id="security" className="py-16 bg-white border-y border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid md:grid-cols-3 gap-8 items-center">
            <div className="md:col-span-1">
              <span className="text-xs font-semibold uppercase tracking-wider text-blue-600">Enterprise Security</span>
              <h2 className="text-2xl font-bold tracking-tight text-slate-900 font-display mt-1">
                Bank-Grade Protection for Personnel Data
              </h2>
              <p className="text-slate-500 text-xs leading-relaxed mt-2">
                We safeguard confidential compensation records, employee identification documents, and sensitive credentials.
              </p>
            </div>
            <div className="md:col-span-2 grid sm:grid-cols-2 gap-4">
              <div className="rounded-lg border border-slate-200 p-5 bg-slate-50/50">
                <Lock className="h-5 w-5 text-blue-600 mb-2" />
                <h4 className="text-sm font-bold text-slate-900">256-bit Encryption</h4>
                <p className="text-xs text-slate-500 mt-1">All database records and file attachments are encrypted with AES-256 and HTTPS/TLS 1.3.</p>
              </div>
              <div className="rounded-lg border border-slate-200 p-5 bg-slate-50/50">
                <Shield className="h-5 w-5 text-blue-600 mb-2" />
                <h4 className="text-sm font-bold text-slate-900">Granular Role Permissions</h4>
                <p className="text-xs text-slate-500 mt-1">Strict tenant isolation ensuring only authorized HR administrators access payroll and records.</p>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Contact & Consultation Section */}
      <section id="contact-section" className="py-20 md:py-28 bg-[#F8FAFC]">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs grid md:grid-cols-5">
            {/* Left Info Column */}
            <div className="md:col-span-2 bg-[#0F172A] p-8 sm:p-10 text-white flex flex-col justify-between">
              <div>
                <span className="text-xs font-semibold uppercase tracking-wider text-blue-400">Enterprise Inquiries</span>
                <h3 className="text-2xl font-bold tracking-tight font-display mt-2">
                  Ready to modernise your workforce?
                </h3>
                <p className="text-xs text-slate-300 mt-3 leading-relaxed">
                  Connect with our product specialists for an enterprise demonstration or onboarding migration review.
                </p>
              </div>

              <div className="mt-10 space-y-5">
                <div className="flex items-center gap-3">
                  <div className="h-9 w-9 rounded-lg bg-white/10 flex items-center justify-center text-blue-400 shrink-0">
                    <Phone className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium">Direct Line</div>
                    <div className="text-xs font-semibold text-white">+91 95004 06945</div>
                  </div>
                </div>

                <div className="flex items-center gap-3">
                  <div className="h-9 w-9 rounded-lg bg-white/10 flex items-center justify-center text-blue-400 shrink-0">
                    <Mail className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="text-[10px] uppercase tracking-wider text-slate-400 font-medium">Email Inquiries</div>
                    <div className="text-xs font-semibold text-white">support@digidaratechnologies.com</div>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Form Column */}
            <div className="md:col-span-3 p-8 sm:p-10">
              <h4 className="text-lg font-bold text-slate-900 tracking-tight mb-1">
                Schedule a Platform Consultation
              </h4>
              <p className="text-xs text-slate-500 mb-6">
                Fill in your details below and an HR software consultant will reach out.
              </p>

              <form onSubmit={handleSubmit} className="space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Full Name *</label>
                    <input
                      type="text"
                      required
                      value={formData.name}
                      onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                      placeholder="Jane Doe"
                      className="w-full h-10 px-3 rounded-lg border border-slate-300 text-xs focus:border-blue-600 focus:ring-2 focus:ring-blue-600/10"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Work Email *</label>
                    <input
                      type="email"
                      required
                      value={formData.email}
                      onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                      placeholder="jane@company.com"
                      className="w-full h-10 px-3 rounded-lg border border-slate-300 text-xs focus:border-blue-600 focus:ring-2 focus:ring-blue-600/10"
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Phone Number *</label>
                    <input
                      type="tel"
                      required
                      value={formData.phone}
                      onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                      placeholder="+91 98765 43210"
                      className="w-full h-10 px-3 rounded-lg border border-slate-300 text-xs focus:border-blue-600 focus:ring-2 focus:ring-blue-600/10"
                    />
                  </div>
                  <div className="space-y-1">
                    <label className="text-xs font-semibold text-slate-700">Organization Name</label>
                    <input
                      type="text"
                      value={formData.company}
                      onChange={(e) => setFormData({ ...formData, company: e.target.value })}
                      placeholder="Acme Technologies"
                      className="w-full h-10 px-3 rounded-lg border border-slate-300 text-xs focus:border-blue-600 focus:ring-2 focus:ring-blue-600/10"
                    />
                  </div>
                </div>

                <div className="space-y-1">
                  <label className="text-xs font-semibold text-slate-700">Requirements / Team Size</label>
                  <textarea
                    rows={3}
                    value={formData.message}
                    onChange={(e) => setFormData({ ...formData, message: e.target.value })}
                    placeholder="Tell us about your workforce requirements..."
                    className="w-full p-3 rounded-lg border border-slate-300 text-xs focus:border-blue-600 focus:ring-2 focus:ring-blue-600/10 resize-none"
                  />
                </div>

                <Button
                  type="submit"
                  disabled={loading}
                  className="w-full h-10 bg-blue-600 hover:bg-blue-700 text-white text-xs font-semibold rounded-lg shadow-xs transition-colors"
                >
                  {loading ? "Submitting Inquiry..." : "Submit Inquiry"}
                </Button>
              </form>
            </div>
          </div>
        </div>
      </section>

      {/* Clean Enterprise Footer */}
      <footer className="py-10 bg-white border-t border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4 text-xs text-slate-500">
            <div>
              © {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.
            </div>
            <div className="flex items-center gap-6">
              <Link href="/privacy" className="hover:text-slate-900 transition-colors">Privacy Policy</Link>
              <Link href="/terms" className="hover:text-slate-900 transition-colors">Terms of Service</Link>
              <Link href="/help-support" className="hover:text-slate-900 transition-colors">Support</Link>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
