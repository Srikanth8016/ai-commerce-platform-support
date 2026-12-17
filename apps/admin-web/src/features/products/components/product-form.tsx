import * as React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { CategoryResponse } from "@/features/categories/types/category.types";
import type {
  ProductCreatePayload,
  ProductResponse,
} from "@/features/products/types/product.types";

const productFormSchema = z
  .object({
    name: z
      .string()
      .trim()
      .min(1, "Product name is required")
      .max(200, "Product name must be 200 characters or less"),
    slug: z.string().trim().max(220, "Slug must be 220 characters or less").optional(),
    sku: z
      .string()
      .trim()
      .min(1, "SKU is required")
      .max(64, "SKU must be 64 characters or less"),
    brand: z.string().trim().max(120, "Brand must be 120 characters or less").optional(),
    short_description: z
      .string()
      .trim()
      .max(500, "Short description must be 500 characters or less")
      .optional(),
    description: z
      .string()
      .trim()
      .max(10000, "Description must be 10,000 characters or less")
      .optional(),
    base_price: z.coerce
      .number({ invalid_type_error: "Base price must be a valid number" })
      .min(0, "Base price cannot be negative"),
    sale_price: z
      .string()
      .trim()
      .optional()
      .refine(
        (val) => !val || (!Number.isNaN(Number(val)) && Number(val) >= 0),
        "Sale price must be a non-negative number",
      ),
    currency: z
      .string()
      .trim()
      .length(3, "Currency must be a 3-letter ISO code")
      .regex(/^[A-Za-z]{3}$/, "Currency must be a 3-letter ISO code"),
    status: z.enum(["draft", "active", "archived"]),
    is_featured: z.boolean(),
    is_active: z.boolean(),
    category_ids: z.array(z.string()),
  })
  .refine(
    (data) => {
      if (!data.sale_price) return true;
      return Number(data.sale_price) <= data.base_price;
    },
    {
      message: "Sale price cannot exceed base price",
      path: ["sale_price"],
    },
  );

type ProductFormValues = z.infer<typeof productFormSchema>;

interface ProductFormProps {
  title: string;
  description: string;
  initialProduct?: ProductResponse;
  categories: CategoryResponse[];
  submitLabel: string;
  isSubmitting: boolean;
  serverError?: string | null;
  onSubmit: (payload: ProductCreatePayload) => Promise<void>;
  onCancel: () => void;
}

export function ProductForm({
  title,
  description,
  initialProduct,
  categories,
  submitLabel,
  isSubmitting,
  serverError,
  onSubmit,
  onCancel,
}: ProductFormProps): React.JSX.Element {
  const {
    register,
    handleSubmit,
    watch,
    setValue,
    formState: { errors },
  } = useForm<ProductFormValues>({
    resolver: zodResolver(productFormSchema),
    defaultValues: {
      name: initialProduct?.name ?? "",
      slug: initialProduct?.slug ?? "",
      sku: initialProduct?.sku ?? "",
      brand: initialProduct?.brand ?? "",
      short_description: initialProduct?.short_description ?? "",
      description: initialProduct?.description ?? "",
      base_price: initialProduct ? Number(initialProduct.base_price) : 0,
      sale_price:
        initialProduct && initialProduct.sale_price !== null
          ? String(initialProduct.sale_price)
          : "",
      currency: initialProduct?.currency ?? "USD",
      status: initialProduct?.status ?? "draft",
      is_featured: initialProduct?.is_featured ?? false,
      is_active: initialProduct?.is_active ?? true,
      category_ids: initialProduct?.category_ids ?? [],
    },
  });

  const selectedCategoryIds = watch("category_ids");

  const toggleCategory = (categoryId: string): void => {
    const exists = selectedCategoryIds.includes(categoryId);
    const next = exists
      ? selectedCategoryIds.filter((id) => id !== categoryId)
      : [...selectedCategoryIds, categoryId];
    setValue("category_ids", next, { shouldDirty: true });
  };

  const handleFormSubmit = async (values: ProductFormValues): Promise<void> => {
    await onSubmit({
      name: values.name,
      slug: values.slug || null,
      sku: values.sku.toUpperCase(),
      brand: values.brand || null,
      short_description: values.short_description || null,
      description: values.description || null,
      base_price: values.base_price.toFixed(2),
      sale_price: values.sale_price ? Number(values.sale_price).toFixed(2) : null,
      currency: values.currency.toUpperCase(),
      status: values.status,
      is_featured: values.is_featured,
      is_active: values.is_active,
      category_ids: values.category_ids,
    });
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-6" noValidate>
          {serverError ? (
            <div
              role="alert"
              className="rounded-lg border border-destructive/40 bg-red-50 px-3.5 py-2.5 text-sm text-destructive"
            >
              {serverError}
            </div>
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="prod-name">Product name *</Label>
              <Input
                id="prod-name"
                aria-invalid={Boolean(errors.name)}
                {...register("name")}
                placeholder="e.g., Wireless Noise-Cancelling Headphones"
              />
              {errors.name ? (
                <p className="text-xs text-destructive">{errors.name.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="prod-sku">SKU *</Label>
              <Input
                id="prod-sku"
                aria-invalid={Boolean(errors.sku)}
                {...register("sku")}
                placeholder="e.g., WH-1000XM5"
              />
              {errors.sku ? (
                <p className="text-xs text-destructive">{errors.sku.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="prod-slug">Slug (optional)</Label>
              <Input
                id="prod-slug"
                aria-invalid={Boolean(errors.slug)}
                {...register("slug")}
                placeholder="Auto-generated if blank"
              />
              {errors.slug ? (
                <p className="text-xs text-destructive">{errors.slug.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="prod-brand">Brand</Label>
              <Input
                id="prod-brand"
                aria-invalid={Boolean(errors.brand)}
                {...register("brand")}
                placeholder="e.g., AudioTech"
              />
              {errors.brand ? (
                <p className="text-xs text-destructive">{errors.brand.message}</p>
              ) : null}
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div className="space-y-2">
              <Label htmlFor="prod-base-price">Base price *</Label>
              <Input
                id="prod-base-price"
                type="number"
                step="0.01"
                min="0"
                aria-invalid={Boolean(errors.base_price)}
                {...register("base_price")}
              />
              {errors.base_price ? (
                <p className="text-xs text-destructive">{errors.base_price.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="prod-sale-price">Sale price (optional)</Label>
              <Input
                id="prod-sale-price"
                type="number"
                step="0.01"
                min="0"
                aria-invalid={Boolean(errors.sale_price)}
                {...register("sale_price")}
                placeholder="Optional discount price"
              />
              {errors.sale_price ? (
                <p className="text-xs text-destructive">{errors.sale_price.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="prod-currency">Currency *</Label>
              <Input
                id="prod-currency"
                maxLength={3}
                aria-invalid={Boolean(errors.currency)}
                {...register("currency")}
                placeholder="USD"
              />
              {errors.currency ? (
                <p className="text-xs text-destructive">{errors.currency.message}</p>
              ) : null}
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="prod-short-desc">Short description</Label>
            <Input
              id="prod-short-desc"
              aria-invalid={Boolean(errors.short_description)}
              {...register("short_description")}
              placeholder="Brief summary shown in product cards"
            />
            {errors.short_description ? (
              <p className="text-xs text-destructive">{errors.short_description.message}</p>
            ) : null}
          </div>

          <div className="space-y-2">
            <Label htmlFor="prod-description">Full description</Label>
            <textarea
              id="prod-description"
              rows={4}
              {...register("description")}
              className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent"
              placeholder="Detailed product specifications and features"
            />
            {errors.description ? (
              <p className="text-xs text-destructive">{errors.description.message}</p>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="prod-status">Publishing status</Label>
              <select
                id="prod-status"
                {...register("status")}
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
              >
                <option value="draft">Draft</option>
                <option value="active">Active</option>
                <option value="archived">Archived</option>
              </select>
            </div>

            <div className="flex flex-col justify-end gap-2.5 pb-1">
              <label className="flex items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  {...register("is_active")}
                  className="h-4 w-4 rounded border-input accent-primary"
                />
                <span>Product is active</span>
              </label>
              <label className="flex items-center gap-2 text-sm text-foreground">
                <input
                  type="checkbox"
                  {...register("is_featured")}
                  className="h-4 w-4 rounded border-input accent-primary"
                />
                <span>Featured product</span>
              </label>
            </div>
          </div>

          <div className="space-y-2">
            <Label>Categories</Label>
            {categories.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No categories available yet. You can assign categories later.
              </p>
            ) : (
              <div className="grid gap-2 rounded-lg border border-border p-3 sm:grid-cols-2 md:grid-cols-3">
                {categories.map((cat) => (
                  <label
                    key={cat.id}
                    className="flex items-center gap-2 text-sm text-foreground"
                  >
                    <input
                      type="checkbox"
                      checked={selectedCategoryIds.includes(cat.id)}
                      onChange={() => toggleCategory(cat.id)}
                      className="h-4 w-4 rounded border-input accent-primary"
                    />
                    <span className="truncate">{cat.name}</span>
                  </label>
                ))}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-border pt-4">
            <Button type="button" variant="outline" onClick={onCancel} disabled={isSubmitting}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Saving..." : submitLabel}
            </Button>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
