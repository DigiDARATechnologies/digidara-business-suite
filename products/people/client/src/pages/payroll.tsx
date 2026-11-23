import { useState } from "react";
import { Layout } from "@/components/layout";
import { usePayroll } from "@/hooks/use-payroll";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Download, FileText, ArrowRight, Sparkles } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";
import { PayslipAiExplainerModal } from "@/components/PayslipAiExplainerModal";

export default function Payroll() {
  const [showAiExplainer, setShowAiExplainer] = useState(false);
  // Hardcoding admin employeeId = 1 for demonstration as per implementation notes
  const { data: payroll, isLoading } = usePayroll(1);

  const formatCurrency = (val: string | undefined) => {
    if (!val) return "₹0.00";
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(Number(val));
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Payroll Summary</h1>
            <p className="text-slate-500 mt-1 text-xs font-medium">View and download your salary statements</p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              onClick={() => setShowAiExplainer(true)}
              variant="outline"
              className="border-indigo-200 text-indigo-700 bg-indigo-50/60 hover:bg-indigo-100 text-xs font-medium px-3.5 h-9 rounded-lg shadow-2xs"
            >
              <Sparkles className="h-4 w-4 mr-1.5 text-indigo-600" />
              Explain with AI
            </Button>
            <Button
              className="bg-blue-600 text-white hover:bg-blue-700 text-xs font-medium px-4 h-9 rounded-lg shadow-xs"
            >
              <Download className="h-4 w-4 mr-1.5" />
              Download Payslip
            </Button>
          </div>
        </div>

        <PayslipAiExplainerModal
          isOpen={showAiExplainer}
          onClose={() => setShowAiExplainer(false)}
          employeeId={1}
          month="2023-10"
        />

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <div className="lg:col-span-2 space-y-6">
            <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
              <div className="p-5 sm:p-6 border-b border-slate-200/80 flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 bg-slate-50/50">
                <div>
                  <p className="text-xs font-medium text-blue-600 uppercase tracking-wider mb-0.5">Payment Cycle</p>
                  <h2 className="text-xl font-bold text-slate-900">October 2023</h2>
                </div>
                <div className="sm:text-right">
                  <p className="text-xs font-medium text-slate-500 mb-0.5">Net Salary</p>
                  {isLoading ? (
                    <Skeleton className="h-8 w-32 ml-auto" />
                  ) : (
                    <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 font-display tabular-nums">
                      {formatCurrency(payroll?.netSalary)}
                    </h2>
                  )}
                </div>
              </div>

              <CardContent className="p-0">
                <div className="grid grid-cols-1 md:grid-cols-2 divide-y md:divide-y-0 md:divide-x divide-slate-100">
                  {/* Earnings */}
                  <div className="p-5 sm:p-6">
                    <div className="flex items-center gap-2.5 mb-5">
                      <div className="w-1.5 h-5 bg-emerald-600 rounded-full"></div>
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">Earnings</h3>
                        <p className="text-xs text-slate-500">Fixed & variable components</p>
                      </div>
                    </div>
                    <div className="space-y-3.5">
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">Basic Salary</span>
                        <span className="font-semibold text-slate-900">{formatCurrency(payroll?.basicSalary)}</span>
                      </div>
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">HRA</span>
                        <span className="font-semibold text-slate-900">{formatCurrency(payroll?.hra)}</span>
                      </div>
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">Allowances</span>
                        <span className="font-semibold text-slate-900">{formatCurrency(payroll?.allowances)}</span>
                      </div>
                      <div className="pt-3.5 mt-2 border-t border-slate-100 flex justify-between items-center">
                        <span className="text-xs font-bold text-slate-900">Gross Salary</span>
                        <span className="font-bold text-base text-slate-900">{formatCurrency(payroll?.grossSalary)}</span>
                      </div>
                    </div>
                  </div>

                  {/* Deductions */}
                  <div className="p-5 sm:p-6 bg-slate-50/40">
                    <div className="flex items-center gap-2.5 mb-5">
                      <div className="w-1.5 h-5 bg-rose-600 rounded-full"></div>
                      <div>
                        <h3 className="text-sm font-bold text-slate-900">Deductions</h3>
                        <p className="text-xs text-slate-500">Tax & statutory funds</p>
                      </div>
                    </div>
                    <div className="space-y-3.5">
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">PF Deduction</span>
                        <span className="font-semibold text-rose-600">{formatCurrency(payroll?.deductions)}</span>
                      </div>
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">Income Tax</span>
                        <span className="font-semibold text-slate-500">₹0.00</span>
                      </div>
                      <div className="flex justify-between items-center text-xs">
                        <span className="text-slate-600">Professional Tax</span>
                        <span className="font-semibold text-slate-500">₹0.00</span>
                      </div>
                      <div className="pt-3.5 mt-2 border-t border-slate-100 flex justify-between items-center">
                        <span className="text-xs font-bold text-slate-900">Total Deductions</span>
                        <span className="font-bold text-base text-rose-600">{formatCurrency(payroll?.deductions)}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="space-y-6">
            <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
              <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
                <CardTitle className="text-sm font-bold text-slate-900 flex items-center gap-2">
                  <FileText className="h-4 w-4 text-blue-600" />
                  Payslip History
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="divide-y divide-slate-100">
                  {['September 2023', 'August 2023', 'July 2023'].map((month, i) => (
                    <div key={i} className="p-3.5 px-4 flex items-center justify-between hover:bg-slate-50 cursor-pointer transition-colors group">
                      <div>
                        <p className="font-medium text-slate-900 text-xs">{month}</p>
                        <p className="text-[11px] text-emerald-600 font-medium mt-0.5">Disbursed</p>
                      </div>
                      <Button variant="ghost" size="icon" className="h-7 w-7 text-slate-400 group-hover:text-blue-600">
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card className="bg-white border-slate-200/90 p-5 rounded-xl flex flex-col items-center text-center shadow-xs">
              <div className="p-3 bg-blue-50 text-blue-600 rounded-full mb-3 border border-blue-100">
                <Download className="w-5 h-5" />
              </div>
              <h4 className="text-sm font-bold text-slate-900 mb-1">Annual Tax Statement</h4>
              <p className="text-xs text-slate-500 mb-4 leading-normal">Download consolidated Form 16 and annual statement for tax filing.</p>
              <Button variant="outline" className="w-full text-xs font-medium h-9 rounded-lg border-slate-200 text-slate-700 hover:bg-slate-50">
                Download Annual Summary
              </Button>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}
