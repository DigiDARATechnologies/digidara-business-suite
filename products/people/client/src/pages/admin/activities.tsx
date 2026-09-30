import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Badge } from "@/components/ui/badge";
import { Plus, ListChecks, Calendar, User, Loader2, CheckCircle2, Clock, AlertTriangle, MessageSquareText, TrendingUp } from "lucide-react";
import { getEmployees } from "@/services/api";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { toast } from "sonner";
import { format, isPast, isToday } from "date-fns";

export default function AdminActivityManagement() {
    const [employees, setEmployees] = useState<any[]>([]);
    const [activities, setActivities] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [submitting, setSubmitting] = useState(false);
    
    const [formData, setFormData] = useState({
        employee_id: "",
        task_title: "",
        deadline: ""
    });

    useEffect(() => {
        const loadInitialData = async () => {
            try {
                const emps = await getEmployees();
                setEmployees(emps);
                
                const actRes = await fetchWithAuth('/api/activity/admin/all');
                const actData = await actRes.json();
                if (actData.success) {
                    setActivities(actData.data);
                }
            } catch (err) {
                console.error("Failed to load data:", err);
                toast.error("Failed to load activity management data");
            } finally {
                setLoading(false);
            }
        };
        loadInitialData();
    }, []);

    const fetchActivities = async () => {
        try {
            const actRes = await fetchWithAuth('/api/activity/admin/all');
            const actData = await actRes.json();
            if (actData.success) {
                setActivities(actData.data);
            }
        } catch (err) {
            console.error("Failed to refresh activities:", err);
        }
    };

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        if (!formData.employee_id || !formData.task_title || !formData.deadline) {
            toast.error("Please fill all fields");
            return;
        }

        setSubmitting(true);
        try {
            const res = await fetchWithAuth('/api/activity', {
                method: 'POST',
                body: JSON.stringify(formData)
            });
            const data = await res.json();
            if (data.success) {
                toast.success("Task assigned successfully!");
                setFormData({ employee_id: "", task_title: "", deadline: "" });
                fetchActivities();
            } else {
                toast.error(data.message || "Failed to assign task");
            }
        } catch (err) {
            console.error("Submit error:", err);
            toast.error("An error occurred. Please try again.");
        } finally {
            setSubmitting(false);
        }
    };

    const getStatusBadge = (status: string, deadline: string) => {
        const dateObj = new Date(deadline);
        const overdue = status === 'pending' && isPast(dateObj) && !isToday(dateObj);
        
        if (status === 'completed') {
            return <Badge className="activity-status-badge bg-[#22C55E]/20 text-[#22C55E] border-[#22C55E]/20 shadow-none">Completed</Badge>;
        }
        if (overdue) {
            return <Badge className="activity-status-badge bg-[#EF4444]/20 text-[#EF4444] border-[#EF4444]/20 shadow-none">Overdue</Badge>;
        }
        return <Badge className="activity-status-badge bg-[#F59E0B]/20 text-[#F59E0B] border-[#F59E0B]/20 shadow-none">Pending</Badge>;
    };

    if (loading) {
        return (
            <Layout>
                <div className="flex h-[80vh] items-center justify-center">
                    <Loader2 className="h-8 w-8 animate-spin text-primary" />
                </div>
            </Layout>
        );
    }

    return (
        <Layout>
            <div className="activities-page w-full min-w-0 space-y-8 max-w-[1400px] mx-auto pb-10">
                <div className="flex min-w-0 justify-between items-center">
                    <div className="min-w-0">
                        <h1 className="text-2xl sm:text-3xl font-black text-[#1F2937] tracking-tight [overflow-wrap:anywhere]">Activity Management</h1>
                        <p className="text-sm sm:text-base text-[#6B7280] mt-1 [overflow-wrap:anywhere]">Assign tasks and track employee performance</p>
                    </div>
                </div>
                {/* Summary Stat Cards */}
                <div className="grid min-w-0 grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 auto-rows-fr items-stretch gap-5">

                    {/* Card 1 – Total Tasks Assigned */}
                    <div className="activity-summary-card h-full min-w-0 bg-blue-50 border border-blue-200 rounded-2xl p-5 sm:p-6 flex items-start gap-4 sm:gap-5 hover:shadow-md transition-all duration-300 group">
                        <div className="shrink-0 p-3 rounded-xl bg-blue-600 text-white shadow-md shadow-blue-200 group-hover:scale-105 transition-transform">
                            <ListChecks className="w-6 h-6" />
                        </div>
                        <div className="min-h-full min-w-0 flex flex-col">
                            <p className="text-xs font-semibold text-blue-500 uppercase tracking-widest mb-1 [overflow-wrap:anywhere]">Total Tasks Assigned</p>
                            <p className="text-4xl font-black text-blue-900 tabular-nums break-words">{activities.length || 0}</p>
                            <p className="text-xs text-blue-400 mt-auto pt-2 [overflow-wrap:anywhere]">Across all employees this period</p>
                        </div>
                    </div>

                    {/* Card 2 – Tasks Completed */}
                    <div className="activity-summary-card h-full min-w-0 bg-emerald-50 border border-emerald-200 rounded-2xl p-5 sm:p-6 flex items-start gap-4 sm:gap-5 hover:shadow-md transition-all duration-300 group">
                        <div className="shrink-0 p-3 rounded-xl bg-emerald-600 text-white shadow-md shadow-emerald-200 group-hover:scale-105 transition-transform">
                            <TrendingUp className="w-6 h-6" />
                        </div>
                        <div className="min-h-full min-w-0 flex flex-col">
                            <p className="text-xs font-semibold text-emerald-600 uppercase tracking-widest mb-1 [overflow-wrap:anywhere]">Tasks Completed</p>
                            <p className="text-4xl font-black text-emerald-900 tabular-nums break-words">{activities.filter((a: any) => a.status === 'completed').length || 0}</p>
                            <p className="text-xs text-emerald-400 mt-auto pt-2 [overflow-wrap:anywhere]">Successfully finished by employees</p>
                        </div>
                    </div>

                    {/* Card 3 – Overdue Tasks */}
                    <div className="activity-summary-card h-full min-w-0 bg-red-50 border border-red-200 rounded-2xl p-5 sm:p-6 flex items-start gap-4 sm:gap-5 hover:shadow-md transition-all duration-300 group">
                        <div className="shrink-0 p-3 rounded-xl bg-red-500 text-white shadow-md shadow-red-200 group-hover:scale-105 transition-transform">
                            <AlertTriangle className="w-6 h-6" />
                        </div>
                        <div className="min-h-full min-w-0 flex flex-col">
                            <p className="text-xs font-semibold text-red-500 uppercase tracking-widest mb-1 [overflow-wrap:anywhere]">Overdue Tasks</p>
                            <p className="text-4xl font-black text-red-900 tabular-nums break-words">{activities.filter((a: any) => a.status === 'pending' && isPast(new Date(a.deadline)) && !isToday(new Date(a.deadline))).length || 0}</p>
                            <p className="text-xs text-red-400 mt-1 [overflow-wrap:anywhere]">Past deadline — needs immediate attention</p>
                        </div>
                    </div>

                </div>

                <div className="grid min-w-0 grid-cols-1 xl:grid-cols-3 gap-6 xl:gap-8">
                    {/* Step 2: ASSIGN TASK FORM */}
                    <Card className="h-full min-w-0 bg-white border-[#E5E7EB] shadow-xl xl:col-span-1">
                        <CardHeader className="min-w-0 border-b border-[#E5E7EB] p-5 sm:p-6">
                            <div className="flex min-w-0 items-center gap-3">
                                <div className="h-10 w-10 shrink-0 rounded-xl bg-primary/10 flex items-center justify-center">
                                    <Plus className="h-5 w-5 text-primary" />
                                </div>
                                <div className="min-w-0">
                                    <CardTitle className="text-lg sm:text-xl text-[var(--text-primary)] [overflow-wrap:anywhere]">Assign Task</CardTitle>
                                    <CardDescription className="text-[#6B7280] [overflow-wrap:anywhere]">Create new workload for employee</CardDescription>
                                </div>
                            </div>
                        </CardHeader>
                        <CardContent className="min-w-0 p-5 sm:p-6">
                            <form onSubmit={handleSubmit} className="space-y-6">
                                <div className="min-w-0 space-y-2">
                                    <Label className="block text-[#6B7280] font-bold text-xs uppercase tracking-widest">Select Employee</Label>
                                    <Select 
                                        value={formData.employee_id} 
                                        onValueChange={(v) => setFormData({...formData, employee_id: v})}
                                    >
                                        <SelectTrigger className="w-full min-w-0 bg-[#F8F6F1] border-[#E5E7EB] text-[#1F2937] rounded-xl h-11">
                                            <SelectValue placeholder="Choose an employee" />
                                        </SelectTrigger>
                                        <SelectContent className="bg-white border-[#E5E7EB] text-[#1F2937]">
                                            {employees.map(emp => (
                                                <SelectItem key={emp.id} value={emp.id.toString()}>
                                                    <div className="flex min-w-0 items-center gap-2">
                                                        <User className="h-3 w-3 shrink-0 opacity-50" />
                                                        <span className="min-w-0 [overflow-wrap:anywhere]">{emp.name} ({emp.department})</span>
                                                    </div>
                                                </SelectItem>
                                            ))}
                                        </SelectContent>
                                    </Select>
                                </div>

                                <div className="min-w-0 space-y-2">
                                    <Label className="block text-[#6B7280] font-bold text-xs uppercase tracking-widest">Task Title</Label>
                                    <Input 
                                        className="w-full min-w-0 bg-[#F8F6F1] border-[#E5E7EB] text-[#1F2937] rounded-xl h-11"
                                        placeholder="Enter what needs to be done"
                                        value={formData.task_title}
                                        onChange={(e) => setFormData({...formData, task_title: e.target.value})}
                                    />
                                </div>

                                <div className="min-w-0 space-y-2">
                                    <Label htmlFor="activity-deadline" className="flex min-h-4 items-center text-[#6B7280] font-bold text-xs leading-4 uppercase tracking-widest">Deadline Date</Label>
                                    <div className="activity-deadline-field relative min-w-0 w-full">
                                        <Calendar className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 h-4 w-4 text-[#6B7280] z-10" />
                                        <Input 
                                            id="activity-deadline"
                                            type="date"
                                            className="activity-deadline-input bg-[#F8F6F1] border-[#E5E7EB] text-[#1F2937] rounded-xl"
                                            value={formData.deadline}
                                            onChange={(e) => setFormData({...formData, deadline: e.target.value})}
                                        />
                                    </div>
                                </div>

                                <Button 
                                    className="activity-assign-button w-full min-h-12 whitespace-normal bg-primary hover:bg-primary/90 text-[var(--text-primary)] font-bold rounded-xl transition-all shadow-lg shadow-primary/20"
                                    disabled={submitting}
                                >
                                    {submitting ? <Loader2 className="h-4 w-4 animate-spin mr-2" /> : <ListChecks className="h-4 w-4 mr-2" />}
                                    Assign Task Now
                                </Button>
                            </form>
                        </CardContent>
                    </Card>

                    {/* Step 5: VIEW ALL ACTIVITIES TABLE */}
                    <Card className="h-full min-w-0 bg-white border-[#E5E7EB] shadow-xl xl:col-span-2">
                        <CardHeader className="min-w-0 border-b border-[#E5E7EB] p-5 sm:p-6">
                            <div className="flex min-w-0 items-center gap-3">
                                <div className="h-10 w-10 shrink-0 rounded-xl bg-[#F59E0B]/10 flex items-center justify-center">
                                    <ListChecks className="h-5 w-5 text-[#F59E0B]" />
                                </div>
                                <div className="min-w-0">
                                    <CardTitle className="text-lg sm:text-xl text-[#1F2937] [overflow-wrap:anywhere]">Activity Tracking</CardTitle>
                                    <CardDescription className="text-[#6B7280] [overflow-wrap:anywhere]">Real-time status of all assigned tasks</CardDescription>
                                </div>
                            </div>
                        </CardHeader>
                        <CardContent className="min-w-0 p-0">
                            <div className="w-full min-w-0 overflow-x-auto">
                                <Table className="activities-tracking-table">
                                    <TableHeader className="bg-[#F8F6F1]">
                                        <TableRow className="border-[#E5E7EB]">
                                            <TableHead className="text-[#6B7280] font-bold py-4">Employee</TableHead>
                                            <TableHead className="text-[#6B7280] font-bold py-4">Task Details</TableHead>
                                            <TableHead className="activities-deadline-column text-[#6B7280] font-bold py-4">Deadline</TableHead>
                                            <TableHead className="text-[#6B7280] font-bold py-4">Status</TableHead>
                                            <TableHead className="text-[#6B7280] font-bold py-4">Work Completed</TableHead>
                                        </TableRow>
                                    </TableHeader>
                                    <TableBody>
                                        {activities.length > 0 ? activities.map(act => (
                                            <TableRow key={act.id} className="border-[#E5E7EB] hover:bg-slate-50 transition-colors">
                                                <TableCell className="py-4">
                                                    <div className="min-w-0 flex flex-col">
                                                        <span className="font-bold text-[var(--text-primary)] [overflow-wrap:anywhere]">{act.employee_name}</span>
                                                        <span className="text-[10px] text-[#6B7280] uppercase tracking-wider [overflow-wrap:anywhere]">ID: EMP{act.employee_number ?? act.employee_id}</span>
                                                    </div>
                                                </TableCell>
                                                <TableCell className="py-4 text-[var(--text-primary)] font-medium [overflow-wrap:anywhere]">{act.task_title}</TableCell>
                                                <TableCell className="activities-deadline-column py-4">
                                                    <div className="activity-deadline-display text-sm text-[#6B7280]">
                                                        <Calendar className="h-3.5 w-3.5 shrink-0 opacity-50" aria-hidden="true" />
                                                        <span>{format(new Date(act.deadline), "dd MMM yyyy")}</span>
                                                    </div>
                                                </TableCell>
                                                <TableCell className="py-4">
                                                    {getStatusBadge(act.status, act.deadline)}
                                                </TableCell>
                                                <TableCell className="py-4">
                                                    {act.status === 'completed' ? (
                                                        <div className="flex min-w-0 items-start gap-2 max-w-[200px]">
                                                            <MessageSquareText className="h-4 w-4 text-[#6B7280] shrink-0 mt-1" />
                                                            <span className="min-w-0 text-sm text-[#6B7280] italic line-clamp-2 [overflow-wrap:anywhere]">"{act.completion_note}"</span>
                                                        </div>
                                                    ) : (
                                                        <span className="text-[#4A5568] italic text-xs">Waiting...</span>
                                                    )}
                                                </TableCell>
                                            </TableRow>
                                        )) : (
                                            <TableRow>
                                                <TableCell colSpan={5} className="h-32 text-center text-[#6B7280]">
                                                    No activities found. Start by assigning a task.
                                                </TableCell>
                                            </TableRow>
                                        )}
                                    </TableBody>
                                </Table>
                            </div>
                        </CardContent>
                    </Card>
                </div>
            </div>
        </Layout>
    );
}
