import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import { fetchAllPages } from "./fetchAll";
import type { CallLog, RunSheetRequest, RunSheetResult, SheetStatusResult, StartCallResponse } from "../types";

export const callsKey = ["calls"] as const;

export function useCallLogs(refetchInterval?: number | false) {
  const polling = Boolean(refetchInterval);
  return useQuery({
    // A polling caller (Live Calls) only needs the newest rows every few seconds;
    // everyone else gets the complete history (BUG-004: it used to stop at 100).
    queryKey: polling ? [...callsKey, "live"] : callsKey,
    queryFn: polling
      ? async () => (await api.get<CallLog[]>("/calls/logs", { params: { skip: 0, limit: 100 } })).data
      : () => fetchAllPages<CallLog>("/calls/logs"),
    refetchInterval
  });
}

/** Every call of one customer, fetched by customer id rather than filtered client-side. */
export function useCustomerCallLogs(customerId?: string | number) {
  return useQuery({
    queryKey: [...callsKey, "customer", customerId],
    queryFn: () => fetchAllPages<CallLog>("/calls/logs", { customer_id: customerId }),
    enabled: Boolean(customerId)
  });
}

export function useCallLog(id?: string | number) {
  return useQuery({
    queryKey: ["calls", id],
    queryFn: async () => (await api.get<CallLog>(`/calls/logs/${id}`)).data,
    enabled: Boolean(id)
  });
}

export async function getRecordingUrl(id: number): Promise<string> {
  const { data } = await api.get<Blob>(`/calls/logs/${id}/recording?enhanced=true`, { responseType: "blob" });
  return URL.createObjectURL(data);
}

export function useStartCall() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { customerId: number; campaignId: number }) => {
      const { data } = await api.post<StartCallResponse>(
        `/calls/start/${input.customerId}/${input.campaignId}`
      );
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: callsKey })
  });
}

export function useRunSheet() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: RunSheetRequest) => {
      const { data } = await api.post<RunSheetResult>("/calls/run-sheet", payload);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: callsKey })
  });
}

export function useRunUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { file: File; campaignId: number }) => {
      const form = new FormData();
      form.append("file", input.file);
      form.append("campaign_id", String(input.campaignId));
      const { data } = await api.post<RunSheetResult>(
        "/calls/run-upload",
        form,
        { headers: { "Content-Type": "multipart/form-data" } }
      );
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: callsKey })
  });
}

export async function downloadBulkUploadResults(sheetUrl: string): Promise<void> {
  const { data } = await api.get<Blob>("/calls/bulk-upload-export", {
    params: { sheet_url: sheetUrl },
    responseType: "blob",
  });
  const objectUrl = URL.createObjectURL(data);
  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = `call-results-${sheetUrl.split(":").pop()}.xlsx`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(objectUrl);
}

export function useSheetStatus(sheetUrl: string, enabled: boolean) {
  return useQuery({
    queryKey: ["sheet-status", sheetUrl],
    queryFn: async () => {
      const { data } = await api.get<SheetStatusResult>("/calls/sheet-status", {
        params: { sheet_url: sheetUrl }
      });
      return data;
    },
    enabled,
    refetchInterval: enabled ? 4000 : false
  });
}

export interface BulkUpload {
  upload_id: string;
  sheet_url: string;
  filename: string;
  campaign_id: number | null;
  campaign_name: string | null;
  uploaded_at: string;
  total_rows: number;
  completed: number;
  failed: number;
  cancelled: number;
  in_progress: number;
  pending: number;
}

export function useBulkUploads() {
  return useQuery({
    queryKey: ["bulk-uploads"],
    queryFn: async () => (await api.get<{ uploads: BulkUpload[] }>("/calls/bulk-uploads")).data.uploads,
    refetchInterval: 10000
  });
}

function useBulkControl<TInput, TResult>(request: (input: TInput) => Promise<TResult>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: request,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["sheet-status"] });
      queryClient.invalidateQueries({ queryKey: ["bulk-uploads"] });
    }
  });
}

/** Stop one not-yet-called number. */
export function useStopBulkRow() {
  return useBulkControl(async (input: { uploadId: string; row: number }) =>
    (await api.post(`/calls/bulk-uploads/${input.uploadId}/rows/${input.row}/stop`)).data
  );
}

/** Stop every not-yet-called number in a file; a live call finishes normally. */
export function useStopBulkUpload() {
  return useBulkControl(async (uploadId: string) =>
    (await api.post<{ stopped: number }>(`/calls/bulk-uploads/${uploadId}/stop`)).data
  );
}

/** Put stopped numbers back in the queue: one row, or all when row is omitted. */
export function useResumeBulkUpload() {
  return useBulkControl(async (input: { uploadId: string; row?: number }) =>
    (await api.post<{ resumed: number; started: boolean }>(
      `/calls/bulk-uploads/${input.uploadId}/resume`,
      null,
      { params: input.row === undefined ? {} : { row_index: input.row } }
    )).data
  );
}

/** End the live call for one number. */
export function useHangupBulkRow() {
  return useBulkControl(async (input: { uploadId: string; row: number }) =>
    (await api.post(`/calls/bulk-uploads/${input.uploadId}/rows/${input.row}/hangup`)).data
  );
}

export function useDeleteBulkUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (uploadId: string) => (await api.delete(`/calls/bulk-uploads/${uploadId}`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["bulk-uploads"] })
  });
}
