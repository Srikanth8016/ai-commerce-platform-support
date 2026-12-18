import { apiClient } from "@/lib/api-client";

export interface SavedAddress {
  id: string;
  user_id: string;
  label: string;
  full_name: string;
  phone_number: string | null;
  line1: string;
  line2: string | null;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  is_default_shipping: boolean;
  is_default_billing: boolean;
  created_at: string;
  updated_at: string;
}

export interface AddressListResponse {
  items: SavedAddress[];
  total: number;
}

export interface AddressPayload {
  label: string;
  full_name: string;
  phone_number?: string | null;
  line1: string;
  line2?: string | null;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  is_default_shipping?: boolean;
  is_default_billing?: boolean;
}

export const addressesApi = {
  async listAddresses(): Promise<AddressListResponse> {
    const response = await apiClient.get<AddressListResponse>("/addresses");
    return response.data;
  },

  async createAddress(payload: AddressPayload): Promise<SavedAddress> {
    const response = await apiClient.post<SavedAddress>("/addresses", payload);
    return response.data;
  },

  async updateAddress(addressId: string, payload: Partial<AddressPayload>): Promise<SavedAddress> {
    const response = await apiClient.patch<SavedAddress>(`/addresses/${addressId}`, payload);
    return response.data;
  },

  async setDefaultShipping(addressId: string): Promise<SavedAddress> {
    const response = await apiClient.post<SavedAddress>(`/addresses/${addressId}/default`);
    return response.data;
  },

  async deleteAddress(addressId: string): Promise<void> {
    await apiClient.delete(`/addresses/${addressId}`);
  },
};
