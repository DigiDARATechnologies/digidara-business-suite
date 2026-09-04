// Cache flush edit
import { useState, useEffect, useCallback, useRef } from "react";
import { useAuth } from "./use-auth-hook";

import { fetchWithAuth } from "@/lib/fetch-with-auth";

export function useLeaveRequests(options: { poll?: boolean } = {}) {
    const { poll = true } = options;
    const { user } = useAuth();
    const [data, setData] = useState<any[]>([]);
    const [isLoading, setIsLoading] = useState(true);
    const latestRequestRef = useRef(0);

    const fetchLeaves = useCallback(async () => {
        if (!user) return;
        const requestId = ++latestRequestRef.current;
        try {
            const isAdmin = user.role?.toLowerCase() === "admin" || user.role?.toLowerCase() === "administrator";
            const url = isAdmin 
                ? "/api/approvals/leave" 
                : `/api/leave/history/${user.employee_id || user.id}`;
            
            const res = await fetchWithAuth(url);
            const json = await res.json();
            if (requestId !== latestRequestRef.current) return;
            if (json.success && Array.isArray(json.data)) {
                // Map fields to match leave.tsx expectations
                // leave.tsx expects: startDate, endDate, leaveType, status, reason, appliedDate
                setData(current => {
                    const mapped = json.data.map((l: any) => ({
                        id: l.id,
                        leaveType: l.leave_type || "Casual",
                        startDate: l.start_date,
                        endDate: l.end_date,
                        reason: l.reason,
                        totalDays: Number(l.total_days),
                        status: l.status?.toLowerCase() || 'pending',
                        appliedDate: l.created_at || l.applied_date || current.find(item => String(item.id) === String(l.id))?.appliedDate || new Date().toISOString(),
                        // Add identity fields for admin visibility
                        first_name: l.first_name,
                        last_name: l.last_name,
                        employee_id: l.employee_id,
                        admin_remark: l.admin_remark
                    }));
                    return JSON.stringify(current) === JSON.stringify(mapped) ? current : mapped;
                });
            }
        } catch (e) {
            if (requestId === latestRequestRef.current) {
                console.error("Failed to fetch leaves:", e);
            }
        } finally {
            if (requestId === latestRequestRef.current) {
                setIsLoading(false);
            }
        }
    }, [user]);

    useEffect(() => {
        fetchLeaves();
        
        // Listen for local updates to refetch immediately
        const handleUpdate = () => fetchLeaves();
        window.addEventListener('leave-updated', handleUpdate);
        
        // Poll only on screens that need cross-session live updates. Employee
        // history opts out so its table is not replaced every three seconds.
        const pollInterval = poll
            ? setInterval(() => {
                fetchLeaves();
            }, 3000)
            : undefined;
        
        return () => {
            window.removeEventListener('leave-updated', handleUpdate);
            if (pollInterval) clearInterval(pollInterval);
        };
    }, [fetchLeaves, poll]);

    return { data, isLoading, refetch: fetchLeaves };
}

export function useCreateLeaveRequest() {
    const { user } = useAuth();
    const [isPending, setIsPending] = useState(false);
    
    const mutateAsync = async (values: any) => {
        setIsPending(true);
        console.log("Submitting Leave Request:", values);
        try {
            const payload = {
                employee_id: values.employeeId || user?.employee_id || user?.id,
                leave_type: values.leaveType,
                start_date: values.startDate instanceof Date ? values.startDate.toISOString().split('T')[0] : values.startDate,
                end_date: values.endDate instanceof Date ? values.endDate.toISOString().split('T')[0] : values.endDate,
                total_days: values.total_days ?? 1,
                reason: values.reason,
                contact_number: values.contact_number || "9999999999"
            };

            const res = await fetchWithAuth("/api/leave/apply", {
                method: "POST",
                body: JSON.stringify(payload)
            });

            if (!res.ok) {
                const errorText = await res.text();
                console.error("Server Response Error:", errorText);
                throw new Error(`Server Error: ${res.status}`);
            }

            const json = await res.json();
            if (!json.success) throw new Error(json.message || "Internal Server Error");
            
            // Trigger refetch across components
            window.dispatchEvent(new CustomEvent('leave-updated'));
            return json;
        } catch (err: any) {
            console.error("Mutation Error:", err);
            throw err;
        } finally {
            setIsPending(false);
        }
    };

    return { mutateAsync, isPending };
}

export function useUpdateLeaveRequestStatus() {
    const [isPending, setIsPending] = useState(false);

    const mutateAsync = async ({ id, status, admin_remark }: { id: number, status: string, admin_remark?: string }) => {
        setIsPending(true);
        try {
            const res = await fetchWithAuth(`/api/approvals/leave/${id}`, {
                method: "PUT",
                body: JSON.stringify({ 
                    status: status.charAt(0).toUpperCase() + status.slice(1),
                    admin_remark: admin_remark || ""
                })
            });
            const json = await res.json();
            if (!json.success) throw new Error(json.message);
            
            // Trigger refetch across components
            window.dispatchEvent(new CustomEvent('leave-updated'));
            return json;
        } finally {
            setIsPending(false);
        }
    };

    return { mutateAsync, isPending, mutate: (args: any) => mutateAsync(args) };
}
