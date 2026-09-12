import { useState, useEffect, useCallback } from "react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export function usePayroll(employeeId: number) {
    const [data, setData] = useState<any>(null);
    const [isLoading, setIsLoading] = useState(true);

    const fetchPayroll = useCallback(async () => {
        if (!employeeId) return;
        setIsLoading(true);
        try {
            // Fetch the latest payroll record for the employee
            const res = await fetchWithAuth(`/api/payroll/history/${employeeId}`);
            const json = await res.json();
            if (json.success && json.data && json.data.length > 0) {
                // Return the first (latest) record
                const latest = json.data[0];
                setData({
                    id: latest.id,
                    basicSalary: latest.basic_salary,
                    netSalary: latest.net_salary,
                    month: latest.month,
                    status: latest.status,
                    // Mock additional fields if they don't exist in DB yet
                    hra: latest.basic_salary * 0.4,
                    allowances: 0,
                    grossSalary: latest.basic_salary * 1.4,
                    deductions: (latest.basic_salary * 1.4) - latest.net_salary
                });
            }
        } catch (e) {
            console.error("Failed to fetch payroll:", e);
        } finally {
            setIsLoading(false);
        }
    }, [employeeId]);

    useEffect(() => {
        fetchPayroll();
    }, [fetchPayroll]);

    return { data, isLoading, refetch: fetchPayroll };
}
