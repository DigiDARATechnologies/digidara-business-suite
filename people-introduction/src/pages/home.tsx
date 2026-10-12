import { useState, useEffect } from "react";
import Navbar from "@/components/Navbar";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent } from "@/components/ui/card";
import { useToast } from "@/hooks/use-toast";
import {
  CheckCircle,
  Users,
  Clock,
  FileText,
  Calendar,
  BarChart,
  TrendingUp,
  Shield,
  Target,
  Building,
  Award,
  Zap,
  Star,
  Lightbulb,
  Phone,
  Mail,
  Bot,
  UserRound
} from "lucide-react";
import { motion } from "framer-motion";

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
      const res = await fetch(`${import.meta.env.VITE_PEOPLE_APP_URL || "https://people.digidaraaibusiness.com"}/api/contact`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(formData)
      });
      const data = await res.json();

      if (data.success) {
        toast({
          title: "Message Sent!",
          description: data.message,
        });
        setFormData({ name: "", email: "", phone: "", company: "", message: "" });
      } else {
        throw new Error(data.error || "Failed to send");
      }
    } catch (err: any) {
      toast({
        title: "Error",
        description: err.message,
        variant: "destructive"
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    document.title = "DigiDARA People | HR & Workforce Management Software Trichy";
  }, []);


  const features = [
    { icon: <Users className="h-5 w-5" />, text: "Employee Management" },
    { icon: <Clock className="h-5 w-5" />, text: "Smart Attendance" },
    { icon: <FileText className="h-5 w-5" />, text: "Payslip Generator" },
    { icon: <Calendar className="h-5 w-5" />, text: "Leave Management" },
    { icon: <BarChart className="h-5 w-5" />, text: "HR Analytics" },
    { icon: <Bot className="h-5 w-5" />, text: "AI HR Chatbot" }
  ];

  const coreFeatures = [
    {
      emoji: "👥",
      title: "Employee Profile Management",
      description: "Maintain complete employee records in a centralized system. Store personal details, department information, job roles, and employment data securely with easy access to employee histories and career progression tracking."
    },
    {
      emoji: "⏰",
      title: "Smart Attendance Tracking",
      description: "Track employee attendance with automated check-in and check-out records. Generate accurate attendance reports, support for multiple shifts, overtime tracking, and remote work attendance management."
    },
    {
      emoji: "💰",
      title: "Payslip & Payroll Management",
      description: "Generate professional payslips with detailed salary breakdowns instantly. Automated calculations for deductions, bonuses, and statutory compliances with employee self-service access."
    },
    {
      emoji: "📅",
      title: "Leave Management System",
      description: "Simplify leave requests and approvals with a structured workflow system. Define leave policies, track balances, manage approvals, and keep everything organized and transparent."
    },
    {
      emoji: "🤖",
      title: "Intelligent AI Chatbot",
      description: "Empower your employees with an AI-powered assistant that answers HR queries instantly. From leave policy information to salary details, our bot provides 24/7 support and reduces HR workload."
    }
  ];

  const differentiators = [
    { title: "User-Centric Design", desc: "Intuitive interface designed for both HR teams and employees, ensuring high adoption rates.", icon: <Target className="w-8 h-8" />, color: "from-blue-500 to-indigo-600" },
    { title: "Rapid Implementation", desc: "Quick setup and onboarding process to get your organization running in days, not months.", icon: <Zap className="w-8 h-8" />, color: "from-purple-500 to-pink-600" },
    { title: "Proven Excellence", desc: "Trusted by organizations across Tamil Nadu with a track record of success.", icon: <Award className="w-8 h-8" />, color: "from-green-500 to-emerald-600" },
    { title: "Continuous Innovation", desc: "Regular updates and new features based on customer feedback and industry trends.", icon: <Lightbulb className="w-8 h-8" />, color: "from-red-500 to-orange-600" },
    { title: "Local Expertise", desc: "Developed in Trichy with deep understanding of regional business requirements.", icon: <Star className="w-8 h-8" />, color: "from-yellow-500 to-amber-600" },
    { title: "Dedicated Support", desc: "Comprehensive training, onboarding assistance, and ongoing technical support.", icon: <Shield className="w-8 h-8" />, color: "from-indigo-500 to-violet-600" }
  ];

  const benefits = [
    "Simplify employee management processes",
    "Improve HR team efficiency and productivity",
    "Reduce manual administrative workload",
    "Secure and centralized employee data management",
    "Enable better workforce insights and analytics",
    "Streamline attendance and payroll operations",
    "Enhance employee experience and engagement",
    "Scale with your growing organization"
  ];

  const targetAudience = [
    "Startups and growing companies",
    "Technology companies and IT firms",
    "Educational institutions",
    "Healthcare organizations",
    "Manufacturing units",
    "Service-based businesses",
    "Multi-location enterprises"
  ];

  const useCases = [
    "Automate employee onboarding and documentation",
    "Track attendance and manage shifts efficiently",
    "Generate accurate payslips in seconds",
    "Monitor leave balances and approvals",
    "Access real-time HR analytics and reports",
    "Maintain compliance with labor regulations"
  ];

  const sectionVariants = {
    hidden: { opacity: 0, y: 30 },
    visible: { opacity: 1, y: 0, transition: { duration: 0.8, ease: "easeOut" as const } }
  };

  return (
    <div id="home-page" className="min-h-screen bg-white pb-24 text-slate-900">
      <style>{`
        #home-page {
          --bg-main: #FFFFFF;
          --text-primary: #0F172A;
          --heading: #0F172A;
          --text-secondary: #64748B;
          --border: #E2E8F0;
        }
      `}</style>
      <Navbar />

      {/* Hero Section */}
      <div className="relative overflow-hidden min-h-[90vh] flex items-center pt-24 bg-white">
        {/* Background Layer */}
        <div className="absolute inset-0 z-0">
          <div className="absolute inset-0 bg-gradient-to-br from-blue-50 via-white to-indigo-50"></div>

          {/* Animated Glows */}
          <motion.div
            animate={{ scale: [1, 1.2, 1], opacity: [0.3, 0.5, 0.3] }}
            transition={{ duration: 10, repeat: Infinity, ease: "easeInOut" as const }}
            className="absolute top-1/4 -left-20 w-[600px] h-[600px] bg-blue-400/10 rounded-full blur-[120px]"
          />

          {/* Grid Pattern Overlay */}
          <div className="absolute inset-0 bg-[linear-gradient(to_right,rgba(0,0,0,0.02)_1px,transparent_1px),linear-gradient(to_bottom,rgba(0,0,0,0.02)_1px,transparent_1px)] bg-[size:4rem_4rem]"></div>
        </div>

        <div className="relative z-10 container mx-auto px-6 py-20">
          <div className="grid lg:grid-cols-2 gap-16 items-center">
            <motion.div
              initial={{ opacity: 0, x: -50 }}
              animate={{ opacity: 1, x: 0 }}
              transition={{ duration: 0.8, ease: "easeOut" as const }}
              className="text-left"
            >
              <Badge className="mb-8 px-5 py-2 text-xs font-black bg-blue-100 text-blue-700 border border-blue-200 uppercase tracking-[0.2em] rounded-full">
                🚀 The Future of Workforce Intelligence
              </Badge>
              <h1 className="font-display text-5xl md:text-7xl font-black tracking-tight text-slate-900 leading-[1.1] mb-8">
                Empower Your <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 to-indigo-600">Workforce</span> With DigiDARA
              </h1>
              <p className="text-xl md:text-2xl text-slate-600 mb-12 max-w-2xl font-medium leading-relaxed">
                The all-in-one HR platform for modern growth. Simplify operations, automate payroll, and unlock your team's full potential—all from one intelligent command center.
              </p>

              <div className="flex flex-wrap gap-5 mb-14">
                <Button
                  onClick={() => document.getElementById("contact-section")?.scrollIntoView({ behavior: "smooth" })}
                  size="lg"
                  className="h-16 px-10 text-lg font-black bg-blue-600 hover:bg-blue-700 text-white rounded-2xl shadow-xl transition-all hover:scale-105 hover:-translate-y-1"
                >
                  Start Free Trial
                </Button>
                <Button
                  onClick={() => document.getElementById("contact-section")?.scrollIntoView({ behavior: "smooth" })}
                  variant="outline"
                  size="lg"
                  className="h-16 px-10 text-lg font-black text-slate-900 border-slate-200 hover:bg-slate-50 rounded-2xl transition-all hover:scale-105 hover:-translate-y-1"
                >
                  Explore Demo
                </Button>
              </div>

              <div className="flex items-center gap-8 pt-8 border-t border-slate-100">
                <div className="flex -space-x-3" aria-hidden="true">
                  {[
                    "from-blue-500 to-indigo-600",
                    "from-violet-500 to-purple-600",
                    "from-sky-500 to-cyan-600",
                    "from-emerald-500 to-teal-600",
                  ].map((color) => (
                    <div key={color} className={`w-12 h-12 rounded-full border-2 border-white bg-gradient-to-br ${color} text-white flex items-center justify-center shadow-sm`}>
                      <UserRound className="w-5 h-5" strokeWidth={2.5} />
                    </div>
                  ))}
                </div>
                <div className="text-left">
                  <div className="flex items-center gap-1 mb-1">
                    {[1, 2, 3, 4, 5].map(i => <Star key={i} className="w-4 h-4 fill-yellow-400 text-yellow-400" />)}
                  </div>
                  <p className="text-sm text-slate-500 font-bold uppercase tracking-wider">Trusted by 500+ HR Leaders</p>
                </div>
              </div>
            </motion.div>

            <motion.div
              initial={{ opacity: 0, scale: 0.8 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 1, ease: "easeOut" as const, delay: 0.2 }}
              className="relative hidden lg:block"
            >
              <div className="relative z-10 bg-white shadow-[0_50px_100px_-20px_rgba(0,0,0,0.1)] border border-slate-100 rounded-[3rem] p-8 overflow-hidden group">
                <div className="absolute inset-0 bg-gradient-to-br from-blue-50 to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500"></div>

                {/* Mock UI Elements */}
                <div className="flex items-center justify-between mb-10">
                  <div className="flex gap-2">
                    <div className="w-3 h-3 rounded-full bg-red-400"></div>
                    <div className="w-3 h-3 rounded-full bg-yellow-400"></div>
                    <div className="w-3 h-3 rounded-full bg-green-400"></div>
                  </div>
                  <Badge variant="outline" className="text-slate-400 border-slate-100">Admin Dashboard</Badge>
                </div>

                <div className="space-y-6">
                  <div className="h-32 bg-slate-50 rounded-3xl p-6 border border-slate-100 flex items-center justify-between">
                    <div>
                      <p className="text-slate-400 text-xs font-black uppercase mb-1">Total Employees</p>
                      <h3 className="text-3xl font-black text-slate-900">1,284</h3>
                    </div>
                    <div className="w-16 h-16 rounded-2xl bg-blue-100 flex items-center justify-center text-blue-600">
                      <Users className="w-8 h-8" />
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-6">
                    <div className="bg-slate-50 rounded-3xl p-6 border border-slate-100">
                      <TrendingUp className="w-6 h-6 text-emerald-500 mb-4" />
                      <p className="text-slate-400 text-xs font-black uppercase mb-1">Efficiency</p>
                      <h4 className="text-xl font-black text-slate-900">+24%</h4>
                    </div>
                    <div className="bg-slate-50 rounded-3xl p-6 border border-slate-100">
                      <Zap className="w-6 h-6 text-yellow-500 mb-4" />
                      <p className="text-slate-400 text-xs font-black uppercase mb-1">Tasks</p>
                      <h4 className="text-xl font-black text-slate-900">98%</h4>
                    </div>
                  </div>

                  <div className="h-40 bg-slate-50 rounded-3xl p-6 border border-slate-100">
                    <div className="flex items-center justify-between mb-4">
                      <p className="text-slate-400 text-xs font-black uppercase">Recent Activity</p>
                      <div className="w-2 h-2 rounded-full bg-blue-500 animate-pulse"></div>
                    </div>
                    <div className="space-y-3">
                      {[1, 2].map(i => (
                        <div key={i} className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-slate-200 flex-shrink-0"></div>
                          <div className="h-2 w-full bg-slate-200 rounded-full overflow-hidden">
                            <motion.div
                              initial={{ width: 0 }}
                              animate={{ width: i === 1 ? "70%" : "40%" }}
                              transition={{ duration: 2, delay: 1 }}
                              className="h-full bg-blue-500"
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>

              {/* Decorative elements */}
              <motion.div
                animate={{ y: [0, -20, 0] }}
                transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" as const }}
                className="absolute -top-10 -right-10 w-24 h-24 bg-gradient-to-br from-blue-600 to-indigo-700 rounded-3xl shadow-2xl flex items-center justify-center text-white"
              >
                <Shield className="w-10 h-10" />
              </motion.div>
            </motion.div>
          </div>
        </div>
      </div>

      {/* Features Overview Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-slate-50 relative overflow-hidden">
        <div className="container mx-auto px-4 relative z-10">
          <div className="text-center mb-20">
            <Badge variant="secondary" className="mb-6 px-4 py-1.5 text-xs font-black uppercase tracking-[0.2em] bg-blue-100 text-blue-700">
              🎯 Complete HR Toolkit
            </Badge>
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              Everything You Need to Manage Your Workforce
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Six powerful tools working together to transform your HR operations
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 max-w-7xl mx-auto">
            {features.map((feature, index) => (
              <Card key={index} className="group hover:shadow-2xl transition-all duration-300 border border-slate-100 bg-white rounded-3xl p-4">
                <CardContent className="p-10 text-center">
                  <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-blue-600 text-white mb-6 group-hover:scale-110 transition-transform">
                    {feature.icon}
                  </div>
                  <h3 className="font-black text-xl text-slate-900 group-hover:text-blue-600">{feature.text}</h3>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Core Features Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-white">
        <div className="container mx-auto px-4">
          <div className="text-center mb-20">
            <Badge variant="outline" className="mb-6 px-4 py-1.5 text-xs font-black uppercase tracking-[0.2em] border-blue-200 text-blue-600">
              Core Capabilities
            </Badge>
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              Advanced Employee Management Features
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Powerful tools to streamline your HR operations and boost productivity.
            </p>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 max-w-7xl mx-auto">
            {coreFeatures.map((feature, index) => (
              <Card key={index} className="group hover:shadow-2xl transition-all duration-300 border border-slate-100 bg-slate-50 rounded-[2.5rem] overflow-hidden">
                <CardContent className="p-12">
                  <div className="flex flex-col md:flex-row items-center md:items-start gap-8">
                    <div className="flex-shrink-0 w-20 h-20 rounded-3xl bg-white flex items-center justify-center text-4xl shadow-md group-hover:scale-110 transition-transform">
                      {feature.emoji}
                    </div>
                    <div className="text-center md:text-left">
                      <h3 className="font-black text-2xl text-slate-900 mb-4 group-hover:text-blue-600">
                        {feature.title}
                      </h3>
                      <p className="text-slate-500 text-lg font-medium leading-relaxed">
                        {feature.description}
                      </p>
                    </div>
                  </div>
                </CardContent>
              </Card>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Outcomes Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-slate-50">
        <div className="container mx-auto px-4">
          <div className="text-center mb-20">
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              What You'll Achieve
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Transform your HR operations with measurable improvements.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 max-w-6xl mx-auto">
            {useCases.map((useCase, index) => (
              <div key={index} className="group flex items-center gap-6 p-8 rounded-3xl bg-white border border-slate-100 hover:border-blue-500 hover:shadow-xl transition-all">
                <div className="flex-shrink-0 w-12 h-12 rounded-full bg-emerald-100 flex items-center justify-center group-hover:bg-emerald-500 transition-colors">
                  <CheckCircle className="w-6 h-6 text-emerald-600 group-hover:text-white" />
                </div>
                <span className="text-lg font-black text-slate-800">{useCase}</span>
              </div>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Benefits Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-white">
        <div className="container mx-auto px-4">
          <div className="text-center mb-20">
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              Benefits of DigiDARA People
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Experience the future of workforce management.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 max-w-6xl mx-auto">
            {benefits.map((benefit, index) => (
              <div key={index} className="group flex items-center gap-6 p-8 rounded-3xl bg-slate-50 hover:bg-white hover:shadow-2xl transition-all border border-transparent hover:border-blue-600">
                <div className="flex-shrink-0 w-12 h-12 rounded-full bg-blue-100 flex items-center justify-center group-hover:bg-blue-600 transition-colors">
                  <TrendingUp className="w-6 h-6 text-blue-600 group-hover:text-white" />
                </div>
                <span className="text-lg font-black text-slate-800">{benefit}</span>
              </div>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Target Audience Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-slate-50">
        <div className="container mx-auto px-4">
          <div className="text-center mb-20">
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              Who Should Use This?
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Perfect for organizations of all sizes and industries.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 max-w-6xl mx-auto">
            {targetAudience.map((audience, index) => (
              <div key={index} className="group flex items-center gap-6 p-8 rounded-3xl bg-white hover:shadow-xl transition-all border border-slate-100">
                <div className="flex-shrink-0 w-12 h-12 rounded-full bg-purple-100 flex items-center justify-center group-hover:bg-purple-600 transition-colors">
                  <Building className="w-6 h-6 text-purple-600 group-hover:text-white" />
                </div>
                <span className="text-lg font-black text-slate-800">{audience}</span>
              </div>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Why Choose Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-white overflow-hidden">
        <div className="container mx-auto px-4">
          <div className="max-w-5xl mx-auto">
            <Card className="home-trust-card border-none shadow-3xl bg-slate-900 text-white p-12 md:p-20 rounded-[4rem] relative overflow-hidden">
              <div className="absolute top-0 right-0 w-96 h-96 bg-primary/20 blur-[100px] rounded-full"></div>
              <div className="relative z-10 text-center mb-16">
                <Badge className="mb-6 px-6 py-2 bg-white/10 text-white border-white/20 font-black uppercase tracking-[0.2em]">
                  ✨ Trusted by HR Leaders
                </Badge>
                <h3 className="font-display text-4xl md:text-5xl font-black mb-6 text-white">Why Smart Companies Choose Us?</h3>
                <p className="text-slate-300 text-xl font-medium">Built for efficiency, designed for growth</p>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-8 mb-16 relative z-10">
                {[
                  "Comprehensive employee management",
                  "Automated attendance tracking",
                  "Instant payslip generation",
                  "Streamlined leave workflows",
                  "Real-time HR analytics",
                  "Enterprise-grade security",
                  "Employee self-service portal",
                  "Scalable solution for growth"
                ].map((text, i) => (
                  <div key={i} className="flex items-start gap-4">
                    <div className="mt-1 flex-shrink-0 w-6 h-6 rounded-full bg-emerald-500 flex items-center justify-center">
                      <CheckCircle className="w-4 h-4 text-white" />
                    </div>
                    <p className="text-lg text-slate-200 font-bold">{text}</p>
                  </div>
                ))}
              </div>
              <div className="relative z-10 text-center">
                <Button
                  onClick={() => document.getElementById("contact-section")?.scrollIntoView({ behavior: "smooth" })}
                  size="lg"
                  className="bg-white text-slate-900 hover:bg-slate-100 font-black text-xl px-12 py-8 rounded-2xl shadow-2xl transition-transform hover:scale-105"
                >
                  Contact Our Team
                </Button>
              </div>
            </Card>
          </div>
        </div>
      </motion.section>

      {/* Differentiators Section */}
      <motion.section initial="hidden" whileInView="visible" viewport={{ once: true }} variants={sectionVariants} className="py-32 bg-white">
        <div className="container mx-auto px-4">
          <div className="text-center mb-20">
            <Badge variant="secondary" className="mb-6 px-4 py-1.5 text-xs font-black uppercase tracking-[0.2em] bg-blue-50 text-blue-700">
              🚀 Next-Gen HR Technology
            </Badge>
            <h2 className="font-display text-4xl md:text-6xl font-black text-slate-900 mb-6">
              Why DigiDARA People is Different
            </h2>
            <p className="text-xl text-slate-500 max-w-3xl mx-auto font-medium">
              Modern HR technology built for today's workplace needs
            </p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-10 max-w-7xl mx-auto">
            {differentiators.map((item, index) => (
              <div key={index} className="bg-slate-50 rounded-[3rem] p-12 hover:bg-white hover:shadow-3xl transition-all border border-slate-100 group">
                <div className={`w-16 h-16 rounded-2xl bg-gradient-to-br ${item.color} flex items-center justify-center mb-8 shadow-lg group-hover:scale-110 transition-transform`}>
                  <div className="text-white">{item.icon}</div>
                </div>
                <h3 className="font-black text-2xl text-slate-900 mb-4">{item.title}</h3>
                <p className="text-slate-500 text-lg font-medium leading-relaxed">{item.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </motion.section>

      {/* Contact Section */}
      <section id="contact-section" className="py-32 bg-slate-50">
        <div className="container mx-auto px-4">
          <div className="max-w-6xl mx-auto bg-white rounded-[3rem] shadow-2xl overflow-hidden border border-slate-100">
            <div className="grid grid-cols-1 lg:grid-cols-2">
              <div className="bg-blue-600 p-12 lg:p-20 text-white relative overflow-hidden">
                <div className="absolute top-0 right-0 w-64 h-64 bg-white/10 rounded-full -mr-32 -mt-32 blur-3xl"></div>
                <div className="relative z-10">
                  <Badge className="mb-6 px-4 py-1.5 bg-white/20 text-white border-none font-black uppercase tracking-widest">
                    Get In Touch
                  </Badge>
                  <h2 className="text-4xl md:text-5xl font-black mb-8 leading-tight">
                    Ready to Transform Your Workplace?
                  </h2>
                  <p className="text-blue-100 text-xl font-medium mb-12">
                    Schedule a personalized demo or ask us anything about our workforce solutions.
                  </p>

                  <div className="space-y-8">
                    <div className="flex items-center gap-6">
                      <div className="w-12 h-12 rounded-2xl bg-white/10 flex items-center justify-center">
                        <Phone className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <p className="text-blue-200 text-sm font-bold uppercase tracking-wider">Call Us</p>
                        <p className="text-white text-xl font-black">+91 95004 06945</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-6">
                      <div className="w-12 h-12 rounded-2xl bg-white/10 flex items-center justify-center">
                        <Mail className="w-6 h-6 text-white" />
                      </div>
                      <div>
                        <p className="text-blue-200 text-sm font-bold uppercase tracking-wider">Email Us</p>
                        <p className="text-white text-xl font-black">support@digidaratechnologies.com</p>
                      </div>
                    </div>
                  </div>
                </div>
              </div>

              <div className="p-12 lg:p-20">
                <div className="home-contact-form-title mb-8 flex items-center gap-4 rounded-2xl border border-indigo-100 bg-indigo-50/70 p-4">
                  <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-blue-600 text-white shadow-lg shadow-blue-600/20">
                    <Mail className="h-5 w-5" />
                  </div>
                  <div className="min-w-0">
                    <p className="text-[11px] font-black uppercase tracking-[0.18em] text-blue-600">Contact Form</p>
                    <h3 className="mt-1 text-2xl font-black tracking-tight text-slate-900">Send Us a Message</h3>
                  </div>
                </div>
                <form className="space-y-6" onSubmit={handleSubmit}>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div className="space-y-2">
                      <label className="text-sm font-black text-slate-700 uppercase tracking-wider">Full Name</label>
                      <input
                        type="text"
                        required
                        value={formData.name}
                        onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                        placeholder="John Doe"
                        className="w-full px-6 py-4 rounded-2xl bg-slate-50 border border-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium transition-all"
                      />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-black text-slate-700 uppercase tracking-wider">Email Address</label>
                      <input
                        type="email"
                        required
                        value={formData.email}
                        onChange={(e) => setFormData({ ...formData, email: e.target.value })}
                        placeholder="john@company.com"
                        className="w-full px-6 py-4 rounded-2xl bg-slate-50 border border-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium transition-all"
                      />
                        </div>
                  </div>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    <div className="space-y-2">
                      <label className="text-sm font-black text-slate-700 uppercase tracking-wider">Phone Number</label>
                      <input
                        type="tel"
                        required
                        inputMode="tel"
                        autoComplete="tel"
                        minLength={7}
                        maxLength={20}
                        pattern={"[0-9+\\s()-]{7,20}"}
                        value={formData.phone}
                        onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
                        placeholder="+91 98765 43210"
                        className="w-full px-6 py-4 rounded-2xl bg-slate-50 border border-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium transition-all"
                      />
                    </div>
                    <div className="space-y-2">
                      <label className="text-sm font-black text-slate-700 uppercase tracking-wider">Company Name</label>
                      <input
                        type="text"
                        value={formData.company}
                        onChange={(e) => setFormData({ ...formData, company: e.target.value })}
                        placeholder="Acme Corp"
                        className="w-full px-6 py-4 rounded-2xl bg-slate-50 border border-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium transition-all"
                      />
                    </div>
                  </div>

                  <div className="space-y-2">
                    <label className="text-sm font-black text-slate-700 uppercase tracking-wider">Message</label>
                    <textarea
                      rows={4}
                      value={formData.message}
                      onChange={(e) => setFormData({ ...formData, message: e.target.value })}
                      placeholder="How can we help you?"
                      className="w-full px-6 py-4 rounded-2xl bg-slate-50 border border-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-500 font-medium transition-all resize-none"
                    />
                  </div>

                  <Button
                    type="submit"
                    disabled={loading}
                    className="w-full h-16 text-lg font-black bg-blue-600 hover:bg-blue-700 text-white rounded-2xl shadow-xl transition-all hover:scale-[1.02]"
                  >
                    {loading ? "Sending..." : "Send Message"}
                  </Button>
                </form>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Footer Section */}
      <footer className="py-20 bg-white border-t border-slate-100">
        <div className="container mx-auto px-6">
          <div className="flex flex-col md:flex-row justify-between items-center gap-10 text-center md:text-left">
            <p className="text-[11px] font-black text-slate-900 uppercase tracking-[0.5em] w-full">
              © {new Date().getFullYear()} DigiDARA Technologies. All rights reserved.
            </p>
          </div>
        </div>
      </footer>

    </div>
  );
}
