import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";

export type PermissionGrid = Record<string, Record<string, boolean>>;

export interface PermissionPage {
  key: string;
  label: string;
  description: string;
  actions: string[];
}

export interface PermissionConfiguration {
  roles: { key: string; label: string; editable: boolean }[];
  pages: PermissionPage[];
  action_labels: Record<string, string>;
  permissions: Record<string, PermissionGrid>;
  defaults: Record<string, Record<string, string[]>>;
}

const myKey = ["permissions", "me"] as const;
const configKey = ["permissions", "config"] as const;

/** The signed-in user's own permissions (admins get everything). */
export function useMyPermissions() {
  return useQuery({
    queryKey: myKey,
    queryFn: async () => (await api.get<{ role: string; permissions: PermissionGrid }>("/permissions/me")).data,
    staleTime: 60_000,
  });
}

export function usePermissionConfiguration() {
  return useQuery({
    queryKey: configKey,
    queryFn: async () => (await api.get<PermissionConfiguration>("/permissions")).data,
  });
}

export function useSaveAgentPermissions() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (permissions: PermissionGrid) =>
      (await api.put<PermissionConfiguration>("/permissions/agent", { permissions })).data,
    onSuccess: (data) => {
      queryClient.setQueryData(configKey, data);
      queryClient.invalidateQueries({ queryKey: myKey });
    },
  });
}

export function useResetAgentPermissions() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (_: void) => (await api.post<PermissionConfiguration>("/permissions/agent/reset")).data,
    onSuccess: (data) => {
      queryClient.setQueryData(configKey, data);
      queryClient.invalidateQueries({ queryKey: myKey });
    },
  });
}

/** True when the grid allows the action ("view" for pages, "use" for Playground). */
export function allows(grid: PermissionGrid | undefined, page: string, action = "view"): boolean {
  return Boolean(grid?.[page]?.[action]);
}
