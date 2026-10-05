import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import { fetchAllPages } from "./fetchAll";
import type { Campaign, CampaignPayload, WorkspaceNumber } from "../types";

export const campaignsKey = ["campaigns"] as const;

/** This workspace's own numbers, for the campaign form's number dropdown. */
export function useWorkspaceNumbers() {
  return useQuery({
    queryKey: [...campaignsKey, "phone-numbers"],
    queryFn: async () => (await api.get<WorkspaceNumber[]>("/campaigns/phone-numbers")).data,
  });
}

export function useCampaigns() {
  return useQuery({
    queryKey: campaignsKey,
    queryFn: () => fetchAllPages<Campaign>("/campaigns")
  });
}

/** One campaign by id -- the edit form must never depend on the list containing it. */
export function useCampaign(id?: string | number) {
  return useQuery({
    queryKey: [...campaignsKey, "one", id],
    queryFn: async () => (await api.get<Campaign>(`/campaigns/${id}`)).data,
    enabled: Boolean(id),
    retry: false
  });
}

export function useSaveCampaign() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { id?: number; payload: CampaignPayload }) => {
      const { data } = input.id
        ? await api.put<Campaign>(`/campaigns/${input.id}`, input.payload)
        : await api.post<Campaign>("/campaigns", input.payload);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: campaignsKey, refetchType: "all" })
  });
}

export function useDeleteCampaign() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`/campaigns/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: campaignsKey })
  });
}
