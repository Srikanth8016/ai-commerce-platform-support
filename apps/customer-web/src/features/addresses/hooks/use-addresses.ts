import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { addressesApi, type AddressPayload } from "@/features/addresses/api/addresses-api";
import { extractApiError } from "@/lib/api-client";

export const ADDRESSES_QUERY_KEY = ["account", "addresses"] as const;

export function useSavedAddresses() {
  return useQuery({
    queryKey: ADDRESSES_QUERY_KEY,
    queryFn: () => addressesApi.listAddresses(),
  });
}

export function useCreateAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (payload: AddressPayload) => addressesApi.createAddress(payload),
    onSuccess: () => {
      toast.success("Address saved.");
      void queryClient.invalidateQueries({ queryKey: ADDRESSES_QUERY_KEY });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}

export function useUpdateAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({
      addressId,
      payload,
    }: {
      addressId: string;
      payload: Partial<AddressPayload>;
    }) => addressesApi.updateAddress(addressId, payload),
    onSuccess: () => {
      toast.success("Address updated.");
      void queryClient.invalidateQueries({ queryKey: ADDRESSES_QUERY_KEY });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}

export function useSetDefaultShippingAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (addressId: string) => addressesApi.setDefaultShipping(addressId),
    onSuccess: () => {
      toast.success("Default shipping address updated.");
      void queryClient.invalidateQueries({ queryKey: ADDRESSES_QUERY_KEY });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}

export function useDeleteAddress() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (addressId: string) => addressesApi.deleteAddress(addressId),
    onSuccess: () => {
      toast.success("Address removed.");
      void queryClient.invalidateQueries({ queryKey: ADDRESSES_QUERY_KEY });
    },
    onError: (err) => {
      toast.error(extractApiError(err).message);
    },
  });
}
