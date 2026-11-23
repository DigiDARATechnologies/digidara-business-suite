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
  const userRoleStr = String(user?.role_key || user?.role || "").toLowerCase();
  const isAdmin = userRoleStr === "admin" || userRoleStr === "administrator" || userRoleStr === "company_admin" || userRoleStr === "hr_admin" || userRoleStr.includes("admin");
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
      <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6 gap-4">
        <div>
          <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Leave Management</h1>
          <p className="text-slate-500 mt-1 text-xs font-medium">{isAdmin ? "Review, approve, and assign employee leave requests" : "Track leave balances and submit time-off requests"}</p>
        </div>

        <Dialog open={isOpen} onOpenChange={setIsOpen}>
          <DialogTrigger asChild>
            <Button className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium shadow-xs">
              <Plus className="h-4 w-4 mr-1.5" />
              {isAdmin ? "Assign Leave" : "Apply Leave"}
            </Button>
          </DialogTrigger>
          <DialogContent className="sm:max-w-[480px] bg-white border border-slate-200 rounded-xl shadow-lg p-6">
            <DialogHeader className="mb-4">
              <DialogTitle className="text-lg font-bold text-slate-900">
                {isAdmin ? "Assign Employee Leave" : "Apply for Leave"}
              </DialogTitle>
            </DialogHeader>
            <Form {...form}>
              <form onSubmit={form.handleSubmit(onSubmit)} className="space-y-4">
                {isAdmin && (
                  <FormField
                    control={form.control}
                    name="employeeId"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel className="text-xs font-semibold text-slate-700">Target Employee</FormLabel>
                        <Select onValueChange={(val) => field.onChange(parseInt(val))} defaultValue={field.value.toString()}>
                          <FormControl>
                            <SelectTrigger className="rounded-lg h-9 bg-white border-slate-200 text-slate-900 text-xs">
                              <SelectValue placeholder="Select an employee" />
                            </SelectTrigger>
                          </FormControl>
                          <SelectContent className="bg-white border-slate-200 text-slate-900">
                            {employees?.map((emp: any) => (
                              <SelectItem key={emp.id} value={emp.id.toString()} className="text-xs">
                                {emp.firstName} {emp.lastName} ({emp.department})
                              </SelectItem>
                            ))}
                          </SelectContent>
                        </Select>
                        <FormMessage className="text-rose-600 text-xs" />
                      </FormItem>
                    )}
                  />
                )}
                <FormField
                  control={form.control}
                  name="leaveType"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel className="text-xs font-semibold text-slate-700">Leave Type</FormLabel>
                      <Select onValueChange={field.onChange} defaultValue={field.value}>
                        <FormControl>
                          <SelectTrigger className="rounded-lg h-9 bg-white border-slate-200 text-slate-900 text-xs">
                            <SelectValue placeholder="Select type" />
                          </SelectTrigger>
                        </FormControl>
                        <SelectContent className="bg-white border-slate-200 text-slate-900">
                          <SelectItem value="casual" className="text-xs">Casual Leave</SelectItem>
                          <SelectItem value="sick" className="text-xs">Sick Leave</SelectItem>
                          <SelectItem value="vacation" className="text-xs">Vacation</SelectItem>
                        </SelectContent>
                      </Select>
                      <FormMessage className="text-rose-600 text-xs" />
                    </FormItem>
                  )}
                />
                <div className="grid grid-cols-2 gap-3">
                  <FormField
                    control={form.control}
                    name="startDate"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel className="text-xs font-semibold text-slate-700">Start Date</FormLabel>
                        <FormControl>
                          <Input type="date" className="rounded-lg h-9 bg-white border-slate-200 text-slate-900 text-xs" {...field} />
                        </FormControl>
                        <FormMessage className="text-rose-600 text-xs" />
                      </FormItem>
                    )}
                  />
                  <FormField
                    control={form.control}
                    name="endDate"
                    render={({ field }) => (
                      <FormItem>
                        <FormLabel className="text-xs font-semibold text-slate-700">End Date</FormLabel>
                        <FormControl>
                          <Input type="date" className="rounded-lg h-9 bg-white border-slate-200 text-slate-900 text-xs" {...field} />
                        </FormControl>
                        <FormMessage className="text-rose-600 text-xs" />
                      </FormItem>
                    )}
                  />
                </div>
                <FormField
                  control={form.control}
                  name="reason"
                  render={({ field }) => (
                    <FormItem>
                      <FormLabel className="text-xs font-semibold text-slate-700">Reason</FormLabel>
                      <FormControl>
                        <Textarea
                          placeholder="Provide details for your leave request..."
                          className="rounded-lg bg-white border-slate-200 text-slate-900 resize-none min-h-[90px] p-3 text-xs"
                          {...field}
                        />
                      </FormControl>
                      <FormMessage className="text-rose-600 text-xs" />
                    </FormItem>
                  )}
                />
                <div className="flex justify-end pt-3">
                  <Button type="submit" className="rounded-lg w-full h-9 bg-blue-600 hover:bg-blue-700 text-white font-medium text-xs shadow-xs" disabled={createLeave.isPending}>
                    {createLeave.isPending ? "Submitting..." : (isAdmin ? "Assign Leave" : "Submit Request")}
                  </Button>
                </div>
              </form>
            </Form>
          </DialogContent>
        </Dialog>
      </div>

      {!isAdmin && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
            <CardContent className="p-4 sm:p-5 flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-500">Annual Balance</p>
                <h3 className="text-2xl font-bold text-slate-900 mt-1">20 <span className="text-xs font-normal text-slate-500">days</span></h3>
              </div>
              <div className="h-10 w-10 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
                <CalendarClock className="w-5 h-5" />
              </div>
            </CardContent>
          </Card>
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
            <CardContent className="p-4 sm:p-5 flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-500">Leaves Used</p>
                <h3 className="text-2xl font-bold text-slate-900 mt-1">5 <span className="text-xs font-normal text-slate-500">days</span></h3>
              </div>
              <div className="h-10 w-10 rounded-lg bg-emerald-50 text-emerald-600 border border-emerald-100 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-5 h-5" />
              </div>
            </CardContent>
          </Card>
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl">
            <CardContent className="p-4 sm:p-5 flex items-center justify-between">
              <div>
                <p className="text-xs font-medium text-slate-500">Pending Requests</p>
                <h3 className="text-2xl font-bold text-amber-600 mt-1">1 <span className="text-xs font-normal text-slate-500">request</span></h3>
              </div>
              <div className="h-10 w-10 rounded-lg bg-amber-50 text-amber-600 border border-amber-100 flex items-center justify-center shrink-0">
                <Clock className="w-5 h-5" />
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
        <CardHeader className="border-b border-slate-200/80 p-4 sm:p-5 flex flex-row items-center justify-between">
          <CardTitle className="text-base font-bold text-slate-900 flex items-center">
            <CalendarClock className="h-4 w-4 text-blue-600 mr-2" />
            Request History
          </CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          <div className="overflow-x-auto">
            <Table className="w-full text-left text-sm">
              <TableHeader className="bg-slate-50/80 border-b border-slate-200">
                <TableRow className="border-0">
                  <TableHead className="py-3 px-4 font-semibold text-slate-500 text-xs">Leave Type</TableHead>
                  <TableHead className="py-3 px-4 font-semibold text-slate-500 text-xs">Duration</TableHead>
                  <TableHead className="py-3 px-4 font-semibold text-slate-500 text-xs">Applied On</TableHead>
                  <TableHead className="py-3 px-4 font-semibold text-slate-500 text-xs text-right">Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody className="divide-y divide-slate-100">
                {isLoading ? (
                  <TableRow>
                    <TableCell colSpan={4} className="h-24 text-center text-slate-400 text-xs font-medium">Loading history...</TableCell>
                  </TableRow>
                ) : leaves?.length === 0 ? (
                  <TableRow>
                    <TableCell colSpan={4} className="h-24 text-center text-slate-400 text-xs font-medium">No leave history found</TableCell>
                  </TableRow>
                ) : (
                  leaves?.map((leave: any) => (
                    <TableRow key={leave.id} className="hover:bg-slate-50/60 transition-colors">
                      <TableCell className="py-3 px-4">
                        <p className="font-semibold text-slate-900 text-xs capitalize">{leave.leaveType} Leave</p>
                        <p className="text-xs text-slate-500 mt-0.5 truncate max-w-[280px]">"{leave.reason}"</p>
                      </TableCell>
                      <TableCell className="py-3 px-4 text-xs font-medium text-slate-700">
                        {format(new Date(leave.startDate), "MMM d")} - {format(new Date(leave.endDate), "MMM d, yyyy")}
                      </TableCell>
                      <TableCell className="py-3 px-4 text-xs text-slate-500">
                        {format(new Date(leave.appliedDate), "MMM d, yyyy")}
                      </TableCell>
                      <TableCell className="py-3 px-4 text-right">
                        <div className="flex justify-end items-center gap-2">
                          <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium capitalize border ${
                            leave.status === 'approved' ? 'bg-emerald-50 text-emerald-700 border-emerald-200' :
                            leave.status === 'rejected' ? 'bg-rose-50 text-rose-700 border-rose-200' :
                            'bg-amber-50 text-amber-700 border-amber-200'
                          }`}>
                            <StatusIcon status={leave.status} />
                            {leave.status}
                          </span>
                          {isAdmin && leave.status === 'pending' && (
                            <div className="flex gap-1.5 ml-2">
                              <Button size="sm" className="bg-emerald-600 text-white hover:bg-emerald-700 rounded-lg text-xs font-medium px-2.5 h-7.5 shadow-2xs" onClick={() => updateStatus.mutate({ id: leave.id, status: 'Approved' })}>Approve</Button>
                              <Button size="sm" variant="outline" className="border-rose-200 text-rose-600 hover:bg-rose-50 rounded-lg text-xs font-medium px-2.5 h-7.5" onClick={() => updateStatus.mutate({ id: leave.id, status: 'Rejected' })}>Reject</Button>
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
