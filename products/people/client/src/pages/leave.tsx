import { useState } from "react";
import { useAuth } from "@/hooks/use-auth-hook";
import { Layout } from "@/components/layout";
import { useLeaveRequests, useCreateLeaveRequest, useUpdateLeaveRequestStatus } from "@/hooks/use-leave";
import { useEmployees } from "@/hooks/use-employees";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Form, FormControl, FormField, FormItem, FormLabel, FormMessage } from "@/components/ui/form";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { useForm } from "react-hook-form";
import { CalendarClock, Plus, CheckCircle2, Clock, XCircle } from "lucide-react";
import { format } from "date-fns";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useToast } from "@/hooks/use-toast";

const leaveSchema = z.object({
  leaveType: z.string().min(1, "Leave type is required"),
  startDate: z.string().min(1, "Start date is required"),
  endDate: z.string().min(1, "End date is required"),
  reason: z.string().min(10, "Reason must be at least 10 characters"),
  employeeId: z.number().min(1, "Employee ID is required"), // Required
});

export default function Leave() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const { data: leaves, isLoading } = useLeaveRequests();
  const { data: employees } = useEmployees();
  const createLeave = useCreateLeaveRequest();
  const updateStatus = useUpdateLeaveRequestStatus();
  const [isOpen, setIsOpen] = useState(false);
  const { toast } = useToast();

  const form = useForm<z.infer<typeof leaveSchema>>({
    resolver: zodResolver(leaveSchema),
    defaultValues: {
      employeeId: user?.employee_id || user?.id || 1,
      reason: "",
    }
  });

  const onSubmit = async (values: z.infer<typeof leaveSchema>) => {
    try {
      await createLeave.mutateAsync({
        ...values,
        employeeId: user?.id || 1,
        startDate: new Date(values.startDate),
        endDate: new Date(values.endDate)
      });
      setIsOpen(false);
      form.reset();
      toast({ title: "Success", description: "Leave request submitted successfully." });
    } catch (error) {
      toast({ title: "Error", description: "Failed to submit leave request.", variant: "destructive" });
    }
  };

  const StatusIcon = ({ status }: { status: string }) => {
    if (status === 'approved') return <CheckCircle2 className="h-4 w-4 text-green-500 mr-1.5" />;
    if (status === 'rejected') return <XCircle className="h-4 w-4 text-red-500 mr-1.5" />;
    return <Clock className="h-4 w-4 text-amber-500 mr-1.5" />;
  };

  return (
    <Layout>
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-8 gap-4">
        <div>
          <h1 className="text-4xl font-black font-display text-[#1F2937] tracking-tight uppercase">Leave Management</h1>
          <p className="text-[#6B7280] mt-2 text-xs font-bold tracking-[0.2em] uppercase opacity-70">{isAdmin ? "Review and manage leave requests" : "Track balances and request time off"}</p>
        </div>

          <Dialog open={isOpen} onOpenChange={setIsOpen}>
            <DialogTrigger asChild>
              <Button className="rounded-xl bg-primary hover:bg-primary/90 shadow-md shadow-primary/20">
                <Plus className="h-4 w-4 mr-2" />
                {isAdmin ? "Assign Leave" : "Apply Leave"}
              </Button>
            </DialogTrigger>
            <DialogContent className="sm:max-w-[500px] bg-white border border-[#E5E7EB] rounded-3xl shadow-sm p-0 overflow-hidden">
              <div className="p-10">
                <DialogHeader className="mb-8">
                  <DialogTitle className="text-2xl font-black font-display text-[#1F2937] uppercase tracking-tight">Apply for Leave</DialogTitle>
                </DialogHeader>
                <Form {...form}>
                  <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-6">
                    {isAdmin && (
                      <FormField
                        control={form.control}
                        name="employeeId"
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel className="text-xs font-black uppercase tracking-widest text-[#6B7280]">Target Employee</FormLabel>
                            <Select onValueChange={(val) => field.onChange(parseInt(val))} defaultValue={field.value.toString()}>
                              <FormControl>
                                <SelectTrigger className="rounded-xl h-14 bg-white border-[#E5E7EB] text-[#1F2937]">
                                  <SelectValue placeholder="Select an employee" />
                                </SelectTrigger>
                              </FormControl>
                              <SelectContent className="bg-white border-[#E5E7EB] text-[#1F2937]">
                                {employees?.map((emp: any) => (
                                  <SelectItem key={emp.id} value={emp.id.toString()}>
                                    {emp.firstName} {emp.lastName} ({emp.department})
                                  </SelectItem>
                                ))}
                              </SelectContent>
                            </Select>
                            <FormMessage className="text-[#DC2626] text-[10px] font-bold uppercase" />
                          </FormItem>
                        )}
                      />
                    )}
                    <FormField
                      control={form.control}
                      name="leaveType"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel className="text-xs font-black uppercase tracking-widest text-[#6B7280]">Leave Type</FormLabel>
                          <Select onValueChange={field.onChange} defaultValue={field.value}>
                            <FormControl>
                              <SelectTrigger className="rounded-xl h-14 bg-white border-[#E5E7EB] text-[#1F2937]">
                                <SelectValue placeholder="Select type" />
                              </SelectTrigger>
                            </FormControl>
                            <SelectContent className="bg-white border-[#E5E7EB] text-[#1F2937]">
                              <SelectItem value="casual">Casual Leave</SelectItem>
                              <SelectItem value="sick">Sick Leave</SelectItem>
                              <SelectItem value="vacation">Vacation</SelectItem>
                            </SelectContent>
                          </Select>
                          <FormMessage className="text-[#DC2626] text-[10px] font-bold uppercase" />
                        </FormItem>
                      )}
                    />
                    <div className="grid grid-cols-2 gap-4">
                      <FormField
                        control={form.control}
                        name="startDate"
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel className="text-xs font-black uppercase tracking-widest text-[#6B7280]">Start Date</FormLabel>
                            <FormControl>
                              <Input type="date" className="rounded-xl h-14 bg-white border-[#E5E7EB] text-[#1F2937]" {...field} />
                            </FormControl>
                            <FormMessage className="text-[#DC2626] text-[10px] font-bold uppercase" />
                          </FormItem>
                        )}
                      />
                      <FormField
                        control={form.control}
                        name="endDate"
                        render={({ field }) => (
                          <FormItem>
                            <FormLabel className="text-xs font-black uppercase tracking-widest text-[#6B7280]">End Date</FormLabel>
                            <FormControl>
                              <Input type="date" className="rounded-xl h-14 bg-white border-[#E5E7EB] text-[#1F2937]" {...field} />
                            </FormControl>
                            <FormMessage className="text-[#DC2626] text-[10px] font-bold uppercase" />
                          </FormItem>
                        )}
                      />
                    </div>
                    <FormField
                      control={form.control}
                      name="reason"
                      render={({ field }) => (
                        <FormItem>
                          <FormLabel className="text-xs font-black uppercase tracking-widest text-[#6B7280]">Reason</FormLabel>
                          <FormControl>
                            <Textarea
                              placeholder="Provide details for your leave request..."
                              className="rounded-xl bg-white border-[#E5E7EB] text-[#1F2937] resize-none min-h-[120px] p-4"
                              {...field}
                            />
                          </FormControl>
                          <FormMessage className="text-[#DC2626] text-[10px] font-bold uppercase" />
                        </FormItem>
                      )}
                    />
                    <div className="flex justify-end pt-6">
                      <Button type="submit" className="rounded-2xl w-full h-14 bg-[#2563EB] hover:bg-[#1D4ED8] text-[#1F2937] font-black uppercase tracking-widest transition-all shadow-lg" disabled={createLeave.isPending}>
                        {createLeave.isPending ? "Submitting..." : (isAdmin ? "Assign Leave" : "Submit Request")}
                      </Button>
                    </div>
                  </form>
                </Form>
              </div>
            </DialogContent>
          </Dialog>
      </div>

      {!isAdmin && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-10">
          <Card className="bg-white border-[#E5E7EB] shadow-xl relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-24 h-24 bg-[#2563EB]/5 rounded-full blur-3xl group-hover:bg-[#2563EB]/10 transition-colors"></div>
            <CardContent className="p-8 relative z-10">
              <p className="text-[#2563EB] font-black text-[10px] uppercase tracking-[0.2em] mb-2 opacity-70">Annual Balance</p>
              <h3 className="text-4xl font-black text-[#1F2937] font-display">20<span className="text-lg text-[#6B7280] ml-2 font-bold uppercase tracking-tighter">days</span></h3>
            </CardContent>
          </Card>
          <Card className="bg-white border-[#E5E7EB] shadow-xl relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-24 h-24 bg-[#E2E8F0]/5 rounded-full blur-3xl transition-colors"></div>
            <CardContent className="p-8 relative z-10">
              <p className="text-[#6B7280] font-black text-[10px] uppercase tracking-[0.2em] mb-2 opacity-70">Used</p>
              <h3 className="text-4xl font-black text-[#1F2937] font-display">5<span className="text-lg text-[#6B7280] ml-2 font-bold uppercase tracking-tighter">days</span></h3>
            </CardContent>
          </Card>
          <Card className="bg-white border-[#E5E7EB] shadow-xl relative overflow-hidden group">
            <div className="absolute top-0 right-0 w-24 h-24 bg-[#F59E0B]/5 rounded-full blur-3xl transition-colors"></div>
            <CardContent className="p-8 relative z-10">
              <p className="text-[#D97706] font-black text-[10px] uppercase tracking-[0.2em] mb-2 opacity-70">Pending Approval</p>
              <h3 className="text-4xl font-black text-[#D97706] font-display">1<span className="text-lg text-[#6B7280] ml-2 font-bold uppercase tracking-tighter">request</span></h3>
            </CardContent>
          </Card>
        </div>
      )}

      <Card className="bg-white border-[#E5E7EB] shadow-sm rounded-3xl overflow-hidden">
        <CardHeader className="border-b border-[#E5E7EB] p-8 bg-transparent">
          <CardTitle className="text-xl font-black flex items-center text-[#1F2937] uppercase tracking-wider font-display">
            <CalendarClock className="h-6 w-6 text-[#2563EB] mr-4" />
            Request History
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto custom-scrollbar">
            <Table>
              <TableHeader className="bg-white/50">
                <TableRow className="border-b border-[#E5E7EB]">
                  <TableHead className="py-6 px-8 font-black text-[#6B7280] uppercase text-[10px] tracking-[0.2em]">Leave Type</TableHead>
                  <TableHead className="py-6 px-8 font-black text-[#6B7280] uppercase text-[10px] tracking-[0.2em]">Duration</TableHead>
                  <TableHead className="py-6 px-8 font-black text-[#6B7280] uppercase text-[10px] tracking-[0.2em]">Applied On</TableHead>
                  <TableHead className="py-6 px-8 font-black text-[#6B7280] uppercase text-[10px] tracking-[0.2em] text-right">Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {isLoading ? (
                  <TableRow>
                    <TableCell colSpan={4} className="h-32 text-center text-[#6B7280] font-bold uppercase tracking-widest opacity-50">Loading history...</TableCell>
                  </TableRow>
                ) : leaves?.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={4} className="h-32 text-center text-[#6B7280] font-bold uppercase tracking-widest opacity-50">No leave history found</TableCell>
                  </TableRow>
                ) : (
                  leaves?.map((leave: any) => (
                    <TableRow key={leave.id} className="hover:bg-white/50 border-b border-[#E5E7EB] transition-all duration-300">
                      <TableCell className="py-6 px-8">
                        <p className="font-bold text-[#1F2937] capitalize">{leave.leaveType} Leave</p>
                        <p className="text-xs text-[#6B7280] mt-1 italic opacity-70 truncate max-w-[250px]">{leave.reason}</p>
                      </TableCell>
                      <TableCell className="py-6 px-8 text-sm font-bold text-[#1F2937]">
                        {format(new Date(leave.startDate), "MMM d")} - {format(new Date(leave.endDate), "MMM d, yyyy")}
                      </TableCell>
                      <TableCell className="py-6 px-8 text-sm font-bold text-[#6B7280]">
                        {format(new Date(leave.appliedDate), "MMM d, yyyy")}
                      </TableCell>
                      <TableCell className="py-6 px-8 text-right">
                        <div className="flex justify-end items-center gap-4">
                          <span className={`status-${leave.status.toLowerCase()} inline-flex items-center px-3 py-1.5 rounded-xl text-[10px] font-black uppercase tracking-widest shadow-sm`}>
                            <StatusIcon status={leave.status} />
                            <span className="capitalize">{leave.status}</span>
                          </span>
                          {isAdmin && leave.status === 'pending' && (
                            <div className="flex gap-2">
                              <Button size="sm" className="bg-[#16A34A]/10 text-[#16A34A] hover:bg-[#16A34A]/20 border border-[#16A34A]/20 rounded-xl font-black text-[10px] uppercase px-4 h-9" onClick={() => updateStatus.mutate({ id: leave.id, status: 'Approved' })}>Approve</Button>
                              <Button size="sm" className="bg-[#DC2626]/10 text-[#DC2626] hover:bg-[#DC2626]/20 border border-[#DC2626]/20 rounded-xl font-black text-[10px] uppercase px-4 h-9" onClick={() => updateStatus.mutate({ id: leave.id, status: 'Rejected' })}>Reject</Button>
                            </div>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))
                )}
              </TableBody>
            </Table>
          </div>
        </CardContent>
      </Card>
    </Layout>
  );
}
