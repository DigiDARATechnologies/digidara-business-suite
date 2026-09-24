import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import { fetchAllPages } from "./fetchAll";
import type { Customer, CustomerField, CustomerPayload } from "../types";

export const customersKey = ["customers"] as const;

export function useCustomers() {
  return useQuery({
    queryKey: customersKey,
    queryFn: () => fetchAllPages<Customer>("/customers")
  });
}

/** One customer by id -- not looked up inside a (possibly truncated) list. */
export function useCustomer(id?: string | number) {
  return useQuery({
    queryKey: [...customersKey, "one", id],
    queryFn: async () => (await api.get<Customer>(`/customers/${id}`)).data,
    enabled: Boolean(id),
    retry: false
  });
}

export function useSaveCustomer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { id?: number; payload: CustomerPayload }) => {
      const { data } = input.id
        ? await api.put<Customer>(`/customers/${input.id}`, input.payload)
        : await api.post<Customer>("/customers", input.payload);
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: customersKey })
  });
}

export function useDeleteCustomer() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`/customers/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: customersKey })
  });
}

const fieldsKey = ["customer-fields"] as const;

/** This workspace's custom customer fields (the "Add fields" list). */
export function useCustomerFields() {
  return useQuery({
    queryKey: fieldsKey,
    queryFn: async () => (await api.get<CustomerField[]>("/customers/fields")).data
  });
}

export function useAddCustomerField() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { label: string; type: CustomerField["type"]; options: string[] }) =>
      (await api.post<CustomerField>("/customers/fields", input)).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: fieldsKey })
  });
}

export function useUpdateCustomerField() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (input: { id: number; label: string; type: CustomerField["type"]; options: string[] }) =>
      (await api.put<CustomerField>(`/customers/fields/${input.id}`, { label: input.label, type: input.type, options: input.options })).data,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: fieldsKey })
  });
}

export function useDeleteCustomerField() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      await api.delete(`/customers/fields/${id}`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: fieldsKey })
  });
}
