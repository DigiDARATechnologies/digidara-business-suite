import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export interface CredentialStatus {
  provider: string;
  configured: boolean;
  last_four: string | null;
  rotated_at: string | null;
}

const credentialsKey = ["integrations", "credentials"] as const;

export function useCredentialStatus() {
  return useQuery({
    queryKey: credentialsKey,
    queryFn: async () => (await api.get<CredentialStatus[]>("/integrations/credentials")).data,
  });
}

export function useSaveCredential() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ provider, fields }: { provider: string; fields: Record<string, string> }) =>
      (await api.put(`/integrations/credentials/${provider}`, { fields })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: credentialsKey }),
  });
}

export function useRemoveCredential() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (provider: string) => (await api.delete(`/integrations/credentials/${provider}`)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: credentialsKey }),
  });
}

export interface CrmConnection {
  connected: boolean;
  crm_workspace_name: string | null;
  connected_at?: string | null;
}

const crmConnectionKey = ["integrations", "crm-connection"] as const;

export function useCrmConnection(enabled = true) {
  return useQuery({
    queryKey: crmConnectionKey,
    queryFn: async () => (await api.get<CrmConnection>("/integrations/crm/connection")).data,
    enabled,
    retry: false,
  });
}

export function useConnectCrm() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (code: string) => (await api.post<CrmConnection>("/integrations/crm/connect", { code })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: crmConnectionKey }),
  });
}

export function useDisconnectCrm() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => (await api.delete<CrmConnection>("/integrations/crm/connection")).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: crmConnectionKey }),
  });
}

export type WebhookTier = "hot" | "warm" | "cold" | "unrated" | "not_called";

export interface WebhookDelivery {
  id: number;
  event: string;
  lead_name: string | null;
  status: "delivered" | "failed" | "gave_up";
  attempts: number;
  response_code: number | null;
  error: string | null;
  at: string | null;
  next_attempt_at: string | null;
}

export interface WebhookSettings {
  configured: boolean;
  url?: string;
  auto_send?: boolean;
  secret_hint?: string;
  secret?: string;
  waiting?: Record<WebhookTier | "total", number>;
  deliveries?: WebhookDelivery[];
}

const webhookKey = ["integrations", "webhook"] as const;

export function useWebhook() {
  return useQuery({
    queryKey: webhookKey,
    queryFn: async () => (await api.get<WebhookSettings>("/integrations/webhook")).data,
    retry: false,
  });
}

function useWebhookMutation<TArgs, TResult>(fn: (args: TArgs) => Promise<TResult>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: webhookKey }),
  });
}

export function useSaveWebhook() {
  return useWebhookMutation(async (data: { url: string; auto_send: boolean }) =>
    (await api.put<WebhookSettings>("/integrations/webhook", data)).data);
}

export function useRotateWebhookSecret() {
  return useWebhookMutation(async (_: void) => (await api.post<WebhookSettings>("/integrations/webhook/rotate-secret")).data);
}

export function useRemoveWebhook() {
  return useWebhookMutation(async (_: void) => (await api.delete("/integrations/webhook")).data);
}

export function useTestWebhook() {
  return useWebhookMutation(async (_: void) =>
    (await api.post<{ ok: boolean; status_code: number | null; error: string | null }>("/integrations/webhook/test")).data);
}

export function useSendWebhookNow() {
  return useWebhookMutation(async (tiers: WebhookTier[]) =>
    (await api.post<{ delivered: number; remaining: number }>("/integrations/webhook/send", { tiers })).data);
}
