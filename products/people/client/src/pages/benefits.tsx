import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Shield, HeartPulse, PiggyBank, Laptop, GraduationCap, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function Benefits() {
  const benefits = [
    {
      title: "Medical Protocol",
      description: "Advanced bio-medical, dental, and vision coverage for operatives and dependents.",
      icon: HeartPulse,
      color: "text-[#EF4444]",
      bg: "bg-[#EF4444]/10",
      action: "Review Plans"
    },
    {
      title: "Provident Fund",
      description: "Organization-matched retirement accumulation up to 12% of base salary.",
      icon: PiggyBank,
      color: "text-[#22C55E]",
      bg: "bg-[#22C55E]/10",
      action: "Manage Assets"
    },
    {
      title: "Bonus Matrix",
      description: "Annual performance incentives and profit-sharing dividends.",
      icon: Shield,
      color: "text-[#4A7BF0]",
      bg: "bg-[#4A7BF0]/10",
      action: "Read Protocol"
    },
    {
      title: "Flexible Node",
      description: "Remote operability and asynchronous hours to optimize work-life balance.",
      icon: Laptop,
      color: "text-[#A855F7]",
      bg: "bg-[#A855F7]/10",
      action: "WFH Protocol"
    },
    {
      title: "Tactical Growth",
      description: "Annual stipend for courses, conferences, and technical certifications.",
      icon: GraduationCap,
      color: "text-[#F59E0B]",
      bg: "bg-[#F59E0B]/10",
      action: "Deploy Learning"
    }
  ];

  return (
    <Layout>
      <div className="mb-12">
        <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">Operational Benefits</h1>
        <p className="text-[#6B7280] mt-2 text-sm font-bold tracking-[0.2em] uppercase opacity-80">DigiDARA is invested in your strategic well-being and tactical growth.</p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8 pb-20">
        {benefits.map((benefit, index) => (
          <Card key={index} className="bg-white border-[#E5E7EB] shadow-sm hover:border-[#4A7BF0]/30 transition-all duration-300 overflow-hidden flex flex-col rounded-3xl group">
            <div className="h-1.5 w-full bg-gradient-to-r from-transparent via-[#4A7BF0]/20 to-transparent"></div>
            <CardHeader className="p-8">
              <div className={`h-14 w-14 rounded-2xl flex items-center justify-center mb-6 border border-[var(--bg-main)]/5 shadow-inner group-hover:scale-110 transition-transform ${benefit.bg}`}>
                <benefit.icon className={`h-7 w-7 ${benefit.color}`} />
              </div>
              <CardTitle className="text-xl font-black text-[#1F2937] font-display uppercase tracking-wider">{benefit.title}</CardTitle>
              <p className="text-[11px] font-bold text-[#6B7280] mt-3 leading-relaxed opacity-70 uppercase tracking-widest">
                {benefit.description}
              </p>
            </CardHeader>
            <CardContent className="mt-auto px-8 pb-8 pt-0">
              <Button variant="ghost" className="w-full justify-between bg-[#F8F6F1] hover:bg-white border border-[#E5E7EB] rounded-2xl h-14 px-6 text-[10px] font-black uppercase tracking-[0.2em] text-[#1F2937] group/btn transition-all">
                <span>{benefit.action}</span>
                <ArrowRight className="h-4 w-4 group-hover/btn:translate-x-1 transition-transform text-[#4A7BF0]" />
              </Button>
            </CardContent>
          </Card>
        ))}
      </div>
    </Layout>
  );
}
