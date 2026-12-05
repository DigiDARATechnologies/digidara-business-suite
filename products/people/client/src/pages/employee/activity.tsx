import { useState, useEffect } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CalendarClock, CheckCircle2, Circle, Clock, ListChecks, Activity as ActivityIcon, CheckSquare, AlertCircle, Loader2, MessageSquareText } from "lucide-react";
import { Layout } from "@/components/layout";
import { useAuth } from "@/hooks/use-auth-hook";
import { toast } from "sonner";
import { format, isPast, isToday } from "date-fns";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export default function EmployeeActivity() {
    const { user } = useAuth();
    const [activities, setActivities] = useState<any[]>([]);
    const [loading, setLoading] = useState(true);
    const [updating, setUpdating] = useState<number | null>(null);
    
    // Modal states (Step 2)
    const [isModalOpen, setIsModalOpen] = useState(false);
    const [selectedTaskId, setSelectedTaskId] = useState<number | null>(null);
    const [completionNote, setCompletionNote] = useState("");

    const employeeId = user?.employee_id || user?.id;

    useEffect(() => {
        if (!employeeId) {
            setLoading(false);
            return;
        }
        fetchActivities();
    }, [employeeId]);

    const fetchActivities = async () => {
        try {
            const res = await fetchWithAuth(`/api/activity/employee/${employeeId}`);
            const data = await res.json();
            if (data.success) {
                setActivities(data.data);
            }
        } catch (err) {
            console.error("Fetch activities error:", err);
            toast.error("Failed to load your activities");
        } finally {
            setLoading(false);
        }
    };

    const handleOpenModal = (taskId: number) => {
        setSelectedTaskId(taskId);
        setCompletionNote("");
        setIsModalOpen(true);
    };

    const handleMarkAsDone = async () => {
        if (!selectedTaskId) return;
        
        // Validation (Step 4)
        if (!completionNote.trim() || completionNote.trim().length < 5) {
            toast.error("Please describe your work (min 5 characters)");
            return;
        }

        setUpdating(selectedTaskId);
        try {
            const res = await fetchWithAuth(`/api/activity/${selectedTaskId}/complete`, {
                method: 'PUT',
                body: JSON.stringify({ completion_note: completionNote.trim() })
            });
            const data = await res.json();
            if (data.success) {
                toast.success("Task marked as completed"); // Step 8 success message
                setIsModalOpen(false);
                fetchActivities();
            } else {
                toast.error(data.message || "Failed to update task");
            }
        } catch (err) {
            console.error("Update task error:", err);
            toast.error("An error occurred");
        } finally {
            setUpdating(null);
        }
    };

    const getStatusIcon = (status: string, deadline: string) => {
        const dateObj = new Date(deadline);
        const overdue = status === 'pending' && isPast(dateObj) && !isToday(dateObj);
        
        if (status === 'completed') return <CheckCircle2 className="h-5 w-5 text-[#22C55E]" />;
        if (overdue) return <AlertCircle className="h-5 w-5 text-[#EF4444]" />;
        return <Circle className="h-5 w-5 text-[#6B7280]" />;
    };

    const getStatusBadge = (status: string, deadline: string) => {
        const dateObj = new Date(deadline);
        const overdue = status === 'pending' && isPast(dateObj) && !isToday(dateObj);
        
        if (status === 'completed') return <Badge className="bg-[#22C55E]/20 text-[#22C55E] border-[#22C55E]/20 shadow-none">Completed</Badge>;
        if (overdue) return <Badge className="bg-[#EF4444]/20 text-[#EF4444] border-[#EF4444]/20 shadow-none">Overdue</Badge>;
        return <Badge className="bg-[#F59E0B]/20 text-[#F59E0B] border-[#F59E0B]/20 shadow-none">Pending</Badge>;
    };

    if (loading) {
        return (
            <Layout>
                <div className="flex h-[80vh] items-center justify-center">
                    <Loader2 className="h-8 w-8 animate-spin text-[#4A7BF0]" />
                </div>
            </Layout>
        );
    }

    const totalActivities = activities.length;
    const completedActivities = activities.filter(a => a.status === 'completed').length;
    const pendingActivities = activities.filter(a => a.status === 'pending').length;
    const overdueActivities = activities.filter(a => {
        const dateObj = new Date(a.deadline);
        return a.status === 'pending' && isPast(dateObj) && !isToday(dateObj);
    }).length;

    return (
        <Layout>
            <div className="space-y-6 animate-in fade-in duration-500 w-full pb-12">
                <div className="flex justify-between items-center mb-6">
                    <div>
                        <h2 className="text-3xl font-display font-bold tracking-tight text-[#1F2937] mb-2">My Activity Assignments</h2>
                        <p className="text-[#6B7280]">
                            View and complete tasks assigned to you by the administration.
                        </p>
                    </div>
                </div>

                {/* Analytics Model */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-6">
                    <Card className="bg-indigo-50 border-indigo-200 shadow-sm hover:border-indigo-400 hover:-translate-y-1 transition-all rounded-2xl">
                        <CardContent className="p-7 flex items-center justify-between">
                            <div>
                                <p className="text-indigo-700/70 text-xs font-semibold mb-2 uppercase tracking-wider">Total Tasks</p>
                                <h3 className="text-4xl font-black text-indigo-950">{totalActivities}</h3>
                                <p className="text-indigo-600/60 text-xs font-medium mt-2">Assigned to you</p>
                            </div>
                            <div className="h-14 w-14 bg-white rounded-2xl flex items-center justify-center border border-indigo-200 shadow-sm">
                                <ListChecks className="h-6 w-6 text-indigo-600" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-emerald-50 border-emerald-200 shadow-sm hover:border-emerald-400 hover:-translate-y-1 transition-all rounded-2xl">
                        <CardContent className="p-7 flex items-center justify-between">
                            <div>
                                <p className="text-emerald-700/70 text-xs font-semibold mb-2 uppercase tracking-wider">Completed</p>
                                <h3 className="text-4xl font-black text-emerald-950">{completedActivities}</h3>
                                <p className="text-emerald-600/60 text-xs font-medium mt-2">Tasks finished</p>
                            </div>
                            <div className="h-14 w-14 bg-white rounded-2xl flex items-center justify-center border border-emerald-200 shadow-sm">
                                <CheckCircle2 className="h-6 w-6 text-emerald-600" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-amber-50 border-amber-200 shadow-sm hover:border-amber-400 hover:-translate-y-1 transition-all rounded-2xl">
                        <CardContent className="p-7 flex items-center justify-between">
                            <div>
                                <p className="text-amber-700/70 text-xs font-semibold mb-2 uppercase tracking-wider">Pending</p>
                                <h3 className="text-4xl font-black text-amber-950">{pendingActivities}</h3>
                                <p className="text-amber-600/60 text-xs font-medium mt-2">Awaiting action</p>
                            </div>
                            <div className="h-14 w-14 bg-white rounded-2xl flex items-center justify-center border border-amber-200 shadow-sm">
                                <ActivityIcon className="h-6 w-6 text-amber-600" />
                            </div>
                        </CardContent>
                    </Card>

                    <Card className="bg-rose-50 border-rose-200 shadow-sm hover:border-rose-400 hover:-translate-y-1 transition-all rounded-2xl">
                        <CardContent className="p-7 flex items-center justify-between">
                            <div>
                                <p className="text-rose-700/70 text-xs font-semibold mb-2 uppercase tracking-wider">Overdue</p>
                                <h3 className="text-4xl font-black text-rose-950">{overdueActivities}</h3>
                                <p className="text-rose-600/60 text-xs font-medium mt-2">Past deadline</p>
                            </div>
                            <div className="h-14 w-14 bg-white rounded-2xl flex items-center justify-center border border-rose-200 shadow-sm">
                                <AlertCircle className="h-6 w-6 text-rose-600" />
                            </div>
                        </CardContent>
                    </Card>
                </div>

                <div className="grid grid-cols-1 gap-6">
                    <Card className="border-[#E5E7EB] bg-white shadow-lg overflow-hidden">
                        <CardHeader className="border-b border-[#E5E7EB] pb-4 bg-transparent/[0.02]">
                            <div className="flex items-center gap-3">
                                <div className="h-10 w-10 rounded-xl bg-[#4A7BF0]/10 flex items-center justify-center">
                                    <ActivityIcon className="h-5 w-5 text-[#4A7BF0]" />
                                </div>
                                <div>
                                    <CardTitle className="text-xl text-[#1F2937]">Active Assignments</CardTitle>
                                    <CardDescription className="text-[#6B7280]">
                                        Your currently active work tasks
                                    </CardDescription>
                                </div>
                            </div>
                        </CardHeader>
                        <CardContent className="p-0">
                            {activities.length > 0 ? (
                                <div className="divide-y divide-[#334155]/50">
                                    {activities.map((activity) => (
                                        <div key={activity.id} className="p-6 hover:bg-transparent/[0.02] transition-colors group">
                                            <div className="flex flex-col md:flex-row md:items-start justify-between gap-4">
                                                <div className="flex items-start gap-4 flex-1">
                                                    <div className="mt-1">
                                                        {getStatusIcon(activity.status, activity.deadline)}
                                                    </div>
                                                    <div className="space-y-1">
                                                        <div className="flex items-center gap-3 flex-wrap">
                                                            <h3 className="font-semibold text-[#1F2937] text-lg">{activity.task_title}</h3>
                                                            {getStatusBadge(activity.status, activity.deadline)}
                                                        </div>
                                                        <div className="flex items-center text-xs text-[#6B7280] mt-2">
                                                            <CalendarClock className="h-3.5 w-3.5 mr-1.5 opacity-70" />
                                                            Deadline: {format(new Date(activity.deadline), "dd MMMM yyyy")}
                                                        </div>
                                                        
                                                        {/* Step 6: Show completion note under task */}
                                                        {activity.status === 'completed' && activity.completion_note && (
                                                            <div className="mt-4 p-4 bg-[#F8F6F1]/40 rounded-xl border border-[#E5E7EB] max-w-2xl">
                                                                <p className="text-[10px] font-black text-[#22C55E]/70 uppercase tracking-widest mb-1.5 flex items-center gap-2">
                                                                    <MessageSquareText className="h-3 w-3" /> Work Details
                                                                </p>
                                                                <p className="text-sm text-[#1F2937] leading-relaxed italic">
                                                                    "{activity.completion_note}"
                                                                </p>
                                                            </div>
                                                        )}
                                                    </div>
                                                </div>

                                                <div className="shrink-0 mt-4 md:mt-0">
                                                    {activity.status === 'pending' ? (
                                                        <Button 
                                                            variant="outline" 
                                                            className="border-[#22C55E]/30 text-[#22C55E] hover:bg-[#22C55E] hover:text-[var(--text-primary)] transition-all rounded-xl"
                                                            onClick={() => handleOpenModal(activity.id)}
                                                            disabled={updating === activity.id}
                                                        >
                                                            <CheckCircle2 className="h-4 w-4 mr-2" />
                                                            Mark as Done
                                                        </Button>
                                                    ) : (
                                                        <div className="flex items-center gap-1.5 text-[#22C55E] text-sm font-bold bg-[#22C55E]/10 px-4 py-2 rounded-xl">
                                                            <CheckSquare className="h-4 w-4" /> Completed
                                                        </div>
                                                    )}
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                </div>
                            ) : (
                                <div className="p-12 text-center flex flex-col items-center">
                                    <div className="h-16 w-16 bg-[#F8F6F1]/50 rounded-full flex items-center justify-center mb-4 border border-[#E5E7EB]">
                                        <CheckCircle2 className="h-8 w-8 text-[#6B7280]" />
                                    </div>
                                    <h3 className="text-lg font-bold text-[#1F2937] mb-1">No activities assigned</h3>
                                    <p className="text-[#6B7280] text-sm max-w-md mx-auto">
                                        You don't have any assigned tasks currently.
                                    </p>
                                </div>
                            )}
                        </CardContent>
                    </Card>
                </div>
            </div>

            {/* Step 2 & 3: Completion Modal */}
            <Dialog open={isModalOpen} onOpenChange={setIsModalOpen}>
                <DialogContent className="bg-white border-[#E5E7EB] text-[#1F2937] rounded-2xl max-w-md p-8">
                    <DialogHeader>
                        <div className="h-12 w-12 rounded-2xl bg-[#22C55E]/10 flex items-center justify-center mb-4">
                            <CheckCircle2 className="h-6 w-6 text-[#22C55E]" />
                        </div>
                        <DialogTitle className="text-2xl font-black tracking-tight">Complete Work</DialogTitle>
                    </DialogHeader>
                    
                    <div className="space-y-4 py-4">
                        <div className="space-y-2">
                            <label className="text-[10px] font-black text-[#6B7280] uppercase tracking-[0.2em]">
                                Describe the work completed
                            </label>
                            <Textarea 
                                className="bg-[#F8F6F1] border-[#E5E7EB] rounded-xl min-h-[120px] focus:border-[#4A7BF0]/30 transition-all text-[#1F2937]"
                                placeholder="I have finished the training..."
                                value={completionNote}
                                onChange={(e) => setCompletionNote(e.target.value)}
                            />
                        </div>
                        <p className="text-[10px] text-[#6B7280]">Please provide at least 5 characters to describe your accomplishment.</p>
                    </div>

                    <DialogFooter className="gap-3 sm:gap-0 mt-6">
                        <Button 
                            variant="ghost" 
                            className="bg-transparent text-[#6B7280] hover:text-[var(--text-primary)] hover:bg-[var(--bg-main)]/5 rounded-xl px-6"
                            onClick={() => setIsModalOpen(false)}
                        >
                            Cancel
                        </Button>
                        <Button 
                            className="bg-[#4A7BF0] hover:bg-[#2456E5] text-[var(--text-primary)] font-bold rounded-xl px-8 shadow-lg shadow-[#4A7BF0]/20"
                            onClick={handleMarkAsDone}
                            disabled={updating !== null}
                        >
                            {updating !== null ? <Loader2 className="h-4 w-4 animate-spin" /> : "Submit Work"}
                        </Button>
                    </DialogFooter>
                </DialogContent>
            </Dialog>
        </Layout>
    );
}

