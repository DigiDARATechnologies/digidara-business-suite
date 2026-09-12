import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { Search, Users } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function AttendanceEmployee() {
    const [employeeId, setEmployeeId] = useState("1");
    const [data, setData] = useState<any>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    const fetchEmployeeData = async () => {
        if (!employeeId) return;
        setLoading(true);
        setError(null);
        try {
            const response = await fetchWithAuth(`/api/attendance/employee/${employeeId}`);
            if (!response.ok) throw new Error("Could not find data or invalid ID");
            const result = await response.json();
            setData(result.data || (Array.isArray(result) ? result : result));
        } catch (err: any) {
            setError(err.message || "Failed to fetch attendance");
            setData(null);
        } finally {
            setLoading(false);
        }
    };

    useEffect(() => { fetchEmployeeData(); }, []);

    const kpis = data ? [
        { label: "Total Present", value: data.total_present, color: "text-[#16A34A]", bg: "bg-[#16A34A]/10", border: "border-[#16A34A]/20" },
        { label: "Total Absent", value: data.total_absent, color: "text-[#DC2626]", bg: "bg-[#DC2626]/10", border: "border-[#DC2626]/20" },
        { label: "Total Leave", value: data.total_leave, color: "text-[#D97706]", bg: "bg-[#D97706]/10", border: "border-[#D97706]/20" },
        { label: "Attendance %", value: `${data.percentage}%`, color: "text-[#2563EB]", bg: "bg-[#2563EB]/10", border: "border-[#2563EB]/20" },
        { label: "Total Hours", value: `${data.total_hours}h`, color: "text-[#1F2937]", bg: "bg-[#F8F6F1]", border: "border-[#E5E7EB]" },
    ] : [];

    const statusClass = (status: string) => `status-${status.toLowerCase().replace(/\s+/g, '')}`;

    return (
        <Layout>
            <div className="space-y-6 pb-10 animate-in fade-in duration-500">

                {/* Header */}
                <div className="flex flex-col md:flex-row justify-between items-start md:items-center bg-white p-8 rounded-2xl border border-[#E5E7EB] shadow-xl relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[400px] h-[400px] bg-[#2563EB]/5 rounded-full blur-[100px] pointer-events-none" />
                    <div className="flex items-center gap-4">
                        <div className="p-3.5 bg-white rounded-xl border border-[#E5E7EB] shadow-inner">
                            <Users className="h-6 w-6 text-[#2563EB]" />
                        </div>
                        <div>
                            <h1 className="text-3xl font-black font-display text-[#1F2937] tracking-tight uppercase">Employee Attendance</h1>
                            <p className="text-[#6B7280] mt-1 text-xs font-bold uppercase tracking-widest opacity-70">Search and analyze specific attendance records</p>
                        </div>
                    </div>
                    <div className="flex gap-2 mt-4 md:mt-0">
                        <Input
                            type="number"
                            placeholder="Employee ID"
                            value={employeeId}
                            onChange={(e) => setEmployeeId(e.target.value)}
                            onKeyDown={(e) => e.key === "Enter" && fetchEmployeeData()}
                            className="w-36 bg-white border-[#E5E7EB] text-[#1F2937] rounded-xl h-11 focus:border-[#2563EB]"
                        />
                        <Button
                            onClick={fetchEmployeeData}
                            disabled={loading}
                            className="bg-[#2563EB] hover:bg-[#1D4ED8] text-white rounded-xl h-11 px-5 font-black text-xs uppercase tracking-widest shadow-sm disabled:opacity-70"
                        >
                            <Search className="h-4 w-4 mr-2" />
                            {loading ? "Searching..." : "Search"}
                        </Button>
                    </div>
                </div>

                {/* Error State */}
                {error && (
                    <div className="p-4 bg-[#EF4444]/10 border border-[#EF4444]/20 text-[#EF4444] rounded-xl text-sm font-bold flex items-center gap-2">
                        <span>⚠️</span> {error}
                    </div>
                )}

                {/* Loading */}
                {loading && (
                    <div className="py-16 text-center">
                        <div className="animate-spin h-8 w-8 border-2 border-[#2563EB] border-t-transparent rounded-full mx-auto mb-3" />
                        <p className="text-[#6B7280] text-xs font-black uppercase tracking-widest opacity-70">Loading Records...</p>
                    </div>
                )}

                {data && !loading && (
                    <>
                        {/* KPI Cards */}
                        <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
                            {kpis.map((kpi) => (
                                <Card key={kpi.label} className={`${kpi.bg} border ${kpi.border} rounded-2xl shadow-sm hover:-translate-y-1 transition-transform`}>
                                    <CardContent className="p-4 text-center">
                                        <p className="text-[10px] font-black text-[#6B7280] uppercase tracking-widest mb-2">{kpi.label}</p>
                                        <div className={`text-2xl font-black ${kpi.color}`}>{kpi.value}</div>
                                    </CardContent>
                                </Card>
                            ))}
                        </div>

                        {/* Log History */}
                        <Card className="bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden">
                            <CardHeader className="py-6 px-8 border-b border-[#E5E7EB] bg-transparent">
                                <CardTitle className="text-lg font-black text-[#1F2937] uppercase tracking-widest">Attendance History</CardTitle>
                            </CardHeader>
                            <CardContent className="p-0">
                                <div className="overflow-x-auto custom-scrollbar">
                                    <Table>
                                        <TableHeader className="bg-white/50">
                                            <TableRow className="border-b border-[#E5E7EB] bg-transparent hover:bg-transparent">
                                                {["Date", "Status", "Total Hours", "Remarks"].map(h => (
                                                    <TableHead key={h} className="py-4 px-8 text-[10px] font-black uppercase tracking-widest text-[#6B7280]">{h}</TableHead>
                                                ))}
                                            </TableRow>
                                        </TableHeader>
                                        <TableBody>
                                            {data.records?.map((record: any) => (
                                                <TableRow key={record.id} className="border-b border-[#E5E7EB] hover:bg-white/30 transition-colors">
                                                    <TableCell className="py-6 px-8 font-bold text-[#1F2937]">
                                                        {new Date(record.date).toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })}
                                                    </TableCell>
                                                    <TableCell className="py-6 px-8">
                                                        <span className={`px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest ${statusClass(record.status)}`}>
                                                            {record.status}
                                                        </span>
                                                    </TableCell>
                                                    <TableCell className="py-6 px-8 text-[#6B7280] font-bold">
                                                        {record.total_hours ? `${record.total_hours} hrs` : '—'}
                                                    </TableCell>
                                                    <TableCell className="py-6 px-8 text-[#6B7280] italic opacity-70">
                                                        {record.remarks || 'No notes'}
                                                    </TableCell>
                                                </TableRow>
                                            ))}
                                            {(!data.records || data.records.length === 0) && (
                                                <TableRow>
                                                    <TableCell colSpan={4} className="text-center py-12 text-[#6B7280] font-medium">
                                                        No attendance history found for this employee ID.
                                                    </TableCell>
                                                </TableRow>
                                            )}
                                        </TableBody>
                                    </Table>
                                </div>
                            </CardContent>
                        </Card>
                    </>
                )}

                {/* Empty state — no search done yet */}
                {!data && !loading && !error && (
                    <div className="py-20 text-center">
                        <div className="inline-flex p-8 bg-white rounded-full border border-[#E5E7EB] mb-6 shadow-xl">
                            <Users className="h-10 w-10 text-[#2563EB]" />
                        </div>
                        <p className="text-[#6B7280] font-black text-xs uppercase tracking-[0.4em] opacity-70">Enter Employee ID to fetch attendance records</p>
                    </div>
                )}

            </div>
        </Layout>
    );
}
