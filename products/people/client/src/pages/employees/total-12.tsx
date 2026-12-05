import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Users, Mail, Phone, MapPin, Briefcase, Calendar, Search, Filter, ShieldCheck, UserCheck, X, Activity, Globe, Award, Target, RefreshCw } from "lucide-react";
import { Input } from "@/components/ui/input";
import { Link } from "wouter";
import { getEmployees, Employee } from "@/services/api";

export default function TotalEmployees12() {
    const [searchTerm, setSearchTerm] = useState("");
    const [debouncedSearch, setDebouncedSearch] = useState("");
    const [employees, setEmployees] = useState<Employee[]>([]);
    const [isLoading, setIsLoading] = useState(true);

    // Server-side search debounce: avoid one request per keystroke
    useEffect(() => {
        const timer = setTimeout(() => setDebouncedSearch(searchTerm.trim()), 300);
        return () => clearTimeout(timer);
    }, [searchTerm]);

    useEffect(() => {
        const fetchEmployees = async () => {
            try {
                setIsLoading(true);
                // Search executes on the server (name/email/designation/ID), so
                // results are not limited to a client-filtered first page.
                const data = await getEmployees({ search: debouncedSearch || undefined, page_size: 200 });
                setEmployees(data || []);
            } catch (error) {
                console.error("Error fetching employees:", error);
            } finally {
                setIsLoading(false);
            }
        };

        fetchEmployees();
    }, [debouncedSearch]);

    // Server already applied the search; render the returned rows directly.
    const filteredEmployees = employees;

    return (
        <Layout>
            <div className="space-y-10 pb-20">
                <div className="flex flex-col md:flex-row md:items-center justify-between gap-6">
                    <div className="relative">
                        <div className="absolute -left-4 top-1/2 -translate-y-1/2 w-1 h-12 bg-[#4A7BF0] rounded-full blur-[2px]"></div>
                        <h1 className="text-4xl font-black font-display text-[var(--text-primary)] tracking-tight uppercase">Total {employees.length} Employees</h1>
                        <p className="text-[#6B7280] mt-2 text-sm font-bold tracking-[0.3em] uppercase">Complete workforce directory registry</p>
                    </div>
                    
                    <div className="flex items-center gap-4">
                        <div className="relative group w-full md:w-80">
                            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-4 h-4 text-[#6B7280] group-focus-within:text-[var(--text-primary)] transition-colors" />
                            <Input 
                                placeholder="Search Employee..." 
                                value={searchTerm}
                                onChange={(e) => setSearchTerm(e.target.value)}
                                className="pl-12 bg-[#F8F6F1] border-[#E5E7EB] rounded-2xl h-14 text-[#1F2937] focus:ring-2 focus:ring-[#4A7BF0] transition-all"
                            />
                        </div>
                    </div>
                </div>

                {isLoading ? (
                    <div className="flex flex-col items-center justify-center py-20 space-y-4">
                        <RefreshCw className="w-10 h-10 text-[#4A7BF0] animate-spin" />
                        <p className="text-[#6B7280] font-black uppercase tracking-[0.2em]">Loading Workforce Data...</p>
                    </div>
                ) : filteredEmployees.length === 0 ? (
                    <div className="text-center py-20">
                        <div className="p-10 rounded-[3rem] bg-white border border-[#E5E7EB] inline-block mb-6">
                            <Users className="w-16 h-16 text-[#6B7280]/20 mx-auto" />
                        </div>
                        <h3 className="text-2xl font-black text-[var(--text-primary)] uppercase tracking-tight">No Employees Found</h3>
                        <p className="text-[#6B7280] mt-2 opacity-70">Try adjusting your search criteria or add new staff.</p>
                    </div>
                ) : (
                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-8">
                        {filteredEmployees.map((emp) => (
                            <Link key={emp.id} href={`/employees/profile/${emp.id}`}>
                                <Card className="bg-white border-[#E5E7EB] shadow-lg group hover:shadow-sm hover:border-[#4A7BF0]/30 transition-all duration-500 overflow-hidden relative rounded-[2.5rem] cursor-pointer h-full">
                                    <div className="absolute top-0 right-0 w-32 h-32 bg-primary/5 rounded-full blur-[40px] -mr-16 -mt-16 group-hover:bg-primary/10 transition-colors duration-500"></div>
                                    
                                    <CardContent className="p-8 relative z-10 text-center">
                                        <div className="flex flex-col items-center">
                                            <div className="relative mb-6">
                                                <div className="w-24 h-24 rounded-full bg-gradient-to-br from-[#4A7BF0] to-[#2456E5] flex items-center justify-center text-3xl font-black text-[var(--text-primary)] shadow-sm shadow-blue-500/30 ring-4 ring-[var(--bg-main)]/5 group-hover:scale-110 transition-transform duration-500">
                                                    {emp.name.split(' ').map(n => n[0]).join('')}
                                                </div>
                                                <div className="absolute -bottom-1 -right-1 w-8 h-8 rounded-full bg-emerald-500 border-4 border-[#0B1120] flex items-center justify-center">
                                                    <UserCheck className="w-4 h-4 text-[var(--text-primary)]" />
                                                </div>
                                            </div>

                                            <div className="space-y-1 mb-6">
                                                <h3 className="text-xl font-black text-[var(--text-primary)] group-hover:text-[#4A7BF0] transition-colors">{emp.name}</h3>
                                                <p className="text-[#4A7BF0] text-[10px] font-black uppercase tracking-[0.2em]">{emp.role}</p>
                                            </div>

                                            <div className="w-full flex justify-center gap-4 py-4 border-t border-b border-[#E5E7EB] mb-6">
                                                <div className="text-center">
                                                    <p className="text-[9px] font-black text-[#6B7280] uppercase tracking-widest opacity-70">Dept</p>
                                                    <p className="text-xs font-bold text-[var(--text-primary)] mt-1">{emp.department}</p>
                                                </div>
                                                <div className="w-px h-8 bg-[#334155]"></div>
                                                <div className="text-center">
                                                    <p className="text-[9px] font-black text-[#6B7280] uppercase tracking-widest opacity-70">Status</p>
                                                    <p className="text-xs font-bold text-emerald-400 mt-1">{emp.status || 'Active'}</p>
                                                </div>
                                            </div>

                                            <div className="space-y-3 w-full">
                                                <div className="flex items-center gap-3 text-left p-4 rounded-2xl bg-[#F8F6F1]/50 border border-[#E5E7EB] group-hover:border-[#4A7BF0]/30 transition-colors duration-300">
                                                    <div className="p-2 rounded-lg bg-[#4A7BF0]/10 text-[#4A7BF0]">
                                                        <Mail className="w-4 h-4" />
                                                    </div>
                                                    <span className="text-[11px] font-bold text-[#6B7280] truncate">{emp.email}</span>
                                                </div>
                                                <div className="flex items-center gap-3 text-left p-4 rounded-2xl bg-[#F8F6F1]/50 border border-[#E5E7EB] group-hover:border-[#4A7BF0]/30 transition-colors duration-300">
                                                    <div className="p-2 rounded-lg bg-[#4A7BF0]/10 text-[#4A7BF0]">
                                                        <Calendar className="w-4 h-4" />
                                                    </div>
                                                    <span className="text-[11px] font-bold text-[#6B7280]">Joined {emp.joining_date}</span>
                                                </div>
                                            </div>
                                        </div>
                                    </CardContent>
                                    
                                    <div className="absolute bottom-0 left-0 w-full h-[4px] bg-gradient-to-r from-transparent via-[#4A7BF0] to-transparent opacity-0 group-hover:opacity-100 transition-opacity duration-500 shadow-[0_0_20px_rgba(74, 123, 240,0.5)]"></div>
                                </Card>
                            </Link>
                        ))}
                    </div>
                )}
            </div>
        </Layout>
    );
}
