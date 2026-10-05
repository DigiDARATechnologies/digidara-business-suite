import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface TenantKBDocument {
  doc_id: string;
  lang: string;
  collection: string;
  campaign_id: number | null;
  chunk_count: number;
  updated_at: string | null;
}

export interface AddTenantDocumentInput {
  collection: string;
  doc_id: string;
  text: string;
  lang: string;
  /** null = used by every call; a campaign id = only that campaign's calls. */
  campaign_id: number | null;
  file?: File | null;
}

const TENANT_KB_KEY = ["tenant-knowledge-base", "documents"] as const;

export function useTenantKBDocuments() {
  return useQuery({
    queryKey: TENANT_KB_KEY,
    queryFn: async () => (await api.get<TenantKBDocument[]>("/tenant-knowledge-base/documents")).data,
  });
}

export function useAddTenantDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: AddTenantDocumentInput) => {
      const form = new FormData();
      form.append("collection", payload.collection);
      form.append("doc_id", payload.doc_id);
      form.append("lang", payload.lang);
      form.append("text", payload.text);
      form.append("campaign_id", payload.campaign_id == null ? "" : String(payload.campaign_id));
      if (payload.file) form.append("file", payload.file);
      const { data } = await api.post("/tenant-knowledge-base/documents", form, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TENANT_KB_KEY }),
  });
}

export function useDeleteTenantDocument() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (docId: string) =>
      (await api.delete(`/tenant-knowledge-base/documents/${encodeURIComponent(docId)}`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TENANT_KB_KEY }),
  });
}

/** A branch / contact point. Every branch is given to the AI on every call. */
export interface TenantBranch {
  id: number;
  name: string;
  city: string;
  address: string;
  phone: string | null;
  hours: string | null;
  map_url: string | null;
  sort_order: number;
}

export type TenantBranchInput = Omit<TenantBranch, "id">;

const TENANT_BRANCHES_KEY = ["tenant-knowledge-base", "branches"] as const;

export function useTenantBranches() {
  return useQuery({
    queryKey: TENANT_BRANCHES_KEY,
    queryFn: async () => (await api.get<TenantBranch[]>("/tenant-knowledge-base/branches")).data,
  });
}

export function useAddTenantBranch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (payload: TenantBranchInput) =>
      (await api.post<TenantBranch>("/tenant-knowledge-base/branches", payload)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TENANT_BRANCHES_KEY }),
  });
}

export function useDeleteTenantBranch() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (branchId: number) =>
      (await api.delete(`/tenant-knowledge-base/branches/${branchId}`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: TENANT_BRANCHES_KEY }),
  });
}
