export interface CategoryResponse {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  parent_id: string | null;
  image_url: string | null;
  is_active: boolean;
  display_order: number;
  created_at: string;
  updated_at: string;
}

export interface CategoryCreatePayload {
  name: string;
  slug?: string | null;
  description?: string | null;
  parent_id?: string | null;
  image_url?: string | null;
  is_active: boolean;
  display_order: number;
}

export type CategoryUpdatePayload = Partial<CategoryCreatePayload>;

export interface CategoryDeleteResponse {
  id: string;
  action: "deleted" | "deactivated";
  message: string;
}
