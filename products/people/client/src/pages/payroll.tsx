import { Layout } from "@/components/layout";
import { usePayroll } from "@/hooks/use-payroll";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Download, FileText, ArrowRight } from "lucide-react";
import { Skeleton } from "@/components/ui/skeleton";

export default function Payroll() {
  // Hardcoding admin employeeId = 1 for demonstration as per implementation notes
  const { data: payroll, isLoading } = usePayroll(1);

  const formatCurrency = (val: string | undefined) => {
    if (!val) return "₹0.00";
    return new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' }).format(Number(val));
  };

  return (
    <Layout>
      <div className="space-y-10">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div>
            <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">Payroll Summary</h1>
            <p className="text-[#6B7280] mt-2 text-sm font-bold tracking-[0.2em] uppercase opacity-80">View and download your salary statements</p>
          </div>
          <Button
            className="bg-[#2456E5] text-white font-black text-[10px] uppercase tracking-[0.3em] px-8 py-7 rounded-2xl hover:bg-[#1C44C2] shadow-lg transition-all duration-300 border-none"
          >
            <Download className="h-4 w-4 mr-3" />
            Download Payslip
          </Button>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-10">
          <div className="lg:col-span-2 space-y-8">
            <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden relative group">
              <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-[#2456E5]/5 rounded-full blur-[100px] -z-0 pointer-events-none opacity-50"></div>
              
              <div className="bg-transparent p-10 border-b border-[#E5E7EB] backdrop-blur-md flex flex-col md:flex-row justify-between items-start md:items-center gap-6 relative z-10">
                <div>
                  <p className="text-[10px] font-black text-[#2456E5] uppercase tracking-[0.4em] mb-3">Payment Cycle</p>
                  <h2 className="text-4xl font-black text-[#1F2937] font-display uppercase tracking-tighter">October <span className="text-[#F59E0B]">2023</span></h2>
                </div>
                <div className="text-left md:text-right">
                  <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.4em] mb-2 opacity-80">Net Salary</p>
                  {isLoading ? (
                    <Skeleton className="h-10 w-48 ml-auto bg-white" />
                  ) : (
                    <h2 className="text-5xl font-black text-[#2456E5] font-display tracking-tight drop-shadow-[0_0_15px_rgba(36, 86, 229,0.15)]">
                      {formatCurrency(payroll?.netSalary)}
                    </h2>
                  )}
                </div>
              </div>

              <CardContent className="p-0 relative z-10">
                <div className="grid grid-cols-1 md:grid-cols-2">
                  {/* Earnings Node */}
                  <div className="p-10 border-b border-[#E5E7EB] md:border-b-0 md:border-r">
                    <div className="flex items-center gap-3 mb-10">
                      <div className="w-2 h-10 bg-[#16A34A] rounded-full shadow-[0_0_15px_rgba(22,163,74,0.2)]"></div>
                      <div>
                        <h3 className="text-lg font-black text-[#1F2937] uppercase tracking-wider">Earnings</h3>
                        <p className="text-[9px] font-bold text-[#6B7280] uppercase tracking-widest opacity-80">Monthly Allowances</p>
                      </div>
                    </div>
                    <div className="space-y-6">
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">Basic Salary</span>
                        <span className="text-sm font-bold text-[#1F2937]">{formatCurrency(payroll?.basicSalary)}</span>
                      </div>
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">HRA</span>
                        <span className="text-sm font-bold text-[#1F2937]">{formatCurrency(payroll?.hra)}</span>
                      </div>
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">Allowances</span>
                        <span className="text-sm font-bold text-[#1F2937]">{formatCurrency(payroll?.allowances)}</span>
                      </div>
                      <div className="pt-8 mt-4 border-t border-[#E5E7EB] flex justify-between items-center">
                        <span className="text-xs font-black text-[#D97706] uppercase tracking-[0.3em]">Gross Salary</span>
                        <span className="font-black text-2xl text-[#1F2937]">{formatCurrency(payroll?.grossSalary)}</span>
                      </div>
                    </div>
                  </div>

                  {/* External Drains */}
                  <div className="p-10 bg-[#F8F6F1]/40">
                    <div className="flex items-center gap-3 mb-10">
                      <div className="w-2 h-10 bg-[#DC2626] rounded-full shadow-[0_0_15px_rgba(220,38,38,0.2)]"></div>
                      <div>
                        <h3 className="text-lg font-black text-[#1F2937] uppercase tracking-wider">Deductions</h3>
                        <p className="text-[9px] font-bold text-[#6B7280] uppercase tracking-widest opacity-80">Tax and Provident Fund</p>
                      </div>
                    </div>
                    <div className="space-y-6">
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">PF Deduction</span>
                        <span className="text-sm font-bold text-[#DC2626]">{formatCurrency(payroll?.deductions)}</span>
                      </div>
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">Income Tax</span>
                        <span className="text-sm font-bold text-[#DC2626]">₹0.00</span>
                      </div>
                      <div className="flex justify-between items-center group">
                        <span className="text-xs font-black text-[#6B7280] uppercase tracking-widest group-hover:text-[#1F2937] transition-colors">Professional Tax</span>
                        <span className="text-sm font-bold text-[#DC2626]">₹0.00</span>
                      </div>
                      <div className="pt-8 mt-4 border-t border-[#E5E7EB] flex justify-between items-center">
                        <span className="text-xs font-black text-[#DC2626] uppercase tracking-[0.3em]">Total Deductions</span>
                        <span className="font-black text-2xl text-[#1F2937]">{formatCurrency(payroll?.deductions)}</span>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="space-y-8">
            <Card className="bg-white border-[#E5E7EB] shadow-sm overflow-hidden">
              <CardHeader className="p-8 border-b border-[#E5E7EB]">
                <CardTitle className="text-lg font-black text-[#1F2937] font-display uppercase tracking-widest flex items-center gap-3">
                  <FileText className="h-5 w-5 text-[#2456E5]" />
                  Previous Payslips
                </CardTitle>
              </CardHeader>
              <CardContent className="p-0">
                <div className="divide-y divide-white/5">
                  {['September 2023', 'August 2023', 'July 2023'].map((month, i) => (
                    <div key={i} className="p-6 flex items-center justify-between hover:bg-[#2456E5]/5 cursor-pointer transition-all group border-l-4 border-transparent hover:border-[#2456E5]">
                      <div>
                        <p className="font-bold text-[#1F2937] uppercase tracking-wider text-xs">{month}</p>
                        <p className="text-[9px] font-black text-[#6B7280] uppercase tracking-[0.2em] mt-1 opacity-80 italic">Processed</p>
                      </div>
                      <Button variant="ghost" size="icon" className="text-[#6B7280] group-hover:text-[#2456E5] group-hover:scale-125 transition-all outline-none border-none">
                        <ArrowRight className="h-4 w-4" />
                      </Button>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card className="bg-white border-[#E5E7EB] p-8 flex flex-col items-center text-center shadow-sm">
              <div className="p-4 bg-[#2456E5]/10 rounded-full mb-6 border border-[#2456E5]/20">
                <Download className="w-8 h-8 text-[#2456E5]" />
              </div>
              <h4 className="text-md font-black text-[#1F2937] uppercase tracking-widest mb-2">Annual Report</h4>
              <p className="text-xs text-[#6B7280] font-medium leading-relaxed mb-6 opacity-80 italic">"Download your annual salary statement for tax purposes."</p>
              <Button className="w-full bg-white text-[#1F2937] hover:bg-[#E2E8F0] border border-[#E5E7EB] transition-all font-black text-[10px] uppercase tracking-[0.3em] py-6 rounded-2xl">
                Download Annual Statement
              </Button>
            </Card>
          </div>
        </div>
      </div>
    </Layout>
  );
}
