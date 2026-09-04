import { useState, useEffect, useCallback } from "react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export function useEmployees() {
    const [data, setData] = useState<any[]>([]);
    const [isLoading, setIsLoading] = useState(true);

    const fetchEmployees = useCallback(async () => {
        try {
            const res = await fetchWithAuth("/api/employees");
            const json = await res.json();
            if (json.success) {
                const nextData = Array.isArray(json.data) ? json.data : [];
                setData(current =>
                    JSON.stringify(current) === JSON.stringify(nextData) ? current : nextData
                );
            }
        } catch (e) {
            console.error("Failed to fetch employees:", e);
        } finally {
            setIsLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchEmployees();
        
        // Refresh every 30 seconds for non-critical live feel
        const interval = setInterval(fetchEmployees, 30000);
        return () => clearInterval(interval);
    }, [fetchEmployees]);

    return { data, isLoading, refetch: fetchEmployees };
}

export function useCreateEmployee() {
    const [isPending, setIsPending] = useState(false);
    
    const mutateAsync = async (values: any) => {
        setIsPending(true);
        try {
            const res = await fetchWithAuth("/api/employees", {
                method: "POST",
                body: JSON.stringify(values)
            });
            const json = await res.json();
            if (!json.success) throw new Error(json.message);
            return json;
        } finally {
            setIsPending(false);
        }
    };

    return { mutateAsync, isPending };
}

export function useUpdateEmployee() {
    const [isPending, setIsPending] = useState(false);

    const mutateAsync = async ({ id, ...values }: any) => {
        setIsPending(true);
        try {
            const res = await fetchWithAuth(`/api/employees/${id}`, {
                method: "PUT",
                body: JSON.stringify(values)
            });
            const json = await res.json();
            if (!json.success) throw new Error(json.message);
            return json;
        } finally {
            setIsPending(false);
        }
    };

    return { mutateAsync, isPending };
}
