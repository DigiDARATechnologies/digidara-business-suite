import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Shield, HeartPulse, PiggyBank, Laptop, GraduationCap, ArrowRight } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function Benefits() {
  const benefits = [
    {
      title: "Comprehensive Health Insurance",
      description: "Medical, dental, and vision coverage for employees and enrolled dependents.",
      icon: HeartPulse,
      color: "text-rose-600",
      bg: "bg-rose-50 border-rose-100",
      action: "Review Coverage"
    },
    {
      title: "Provident Fund & Pension",
      description: "Employer-matched retirement savings up to 12% of basic salary.",
      icon: PiggyBank,
      color: "text-emerald-600",
      bg: "bg-emerald-50 border-emerald-100",
      action: "Manage Contribution"
    },
    {
      title: "Performance Bonus & Incentives",
      description: "Semi-annual performance bonuses and profit-sharing dividends.",
      icon: Shield,
      color: "text-blue-600",
      bg: "bg-blue-50 border-blue-100",
      action: "View Guidelines"
    },
    {
      title: "Flexible Work & Remote Support",
      description: "Hybrid work flexibility and home-office equipment reimbursement stipend.",
      icon: Laptop,
      color: "text-purple-600",
      bg: "bg-purple-50 border-purple-100",
      action: "WFH Policy"
    },
    {
      title: "Learning & Professional Growth",
      description: "Annual allowance for courses, technical certifications, and industry conferences.",
      icon: GraduationCap,
      color: "text-amber-600",
      bg: "bg-amber-50 border-amber-100",
      action: "Request Stipend"
    }
  ];

  return (
    <Layout>
      <div className="space-y-6 pb-16">
        <div>
          <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Employee Benefits</h1>
          <p className="text-slate-500 mt-1 text-xs font-medium">Explore company benefits, insurance coverage, and professional growth opportunities.</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {benefits.map((benefit, index) => (
            <Card key={index} className="bg-white border-slate-200/90 shadow-xs hover:border-slate-300 transition-colors rounded-xl overflow-hidden flex flex-col">
              <CardHeader className="p-5 flex-1">
                <div className={`h-10 w-10 rounded-lg flex items-center justify-center mb-4 border ${benefit.bg}`}>
                  <benefit.icon className={`h-5 w-5 ${benefit.color}`} />
                </div>
                <CardTitle className="text-base font-bold text-slate-900">{benefit.title}</CardTitle>
                <p className="text-xs text-slate-500 mt-2 leading-relaxed">
                  {benefit.description}
                </p>
              </CardHeader>
              <CardContent className="px-5 pb-5 pt-0 mt-auto">
                <Button variant="outline" size="sm" className="w-full justify-between border-slate-200 text-slate-700 hover:bg-slate-50 rounded-lg h-8 text-xs font-medium group">
                  <span>{benefit.action}</span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-400 group-hover:text-blue-600 group-hover:translate-x-0.5 transition-all" />
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      </div>
    </Layout>
  );
}