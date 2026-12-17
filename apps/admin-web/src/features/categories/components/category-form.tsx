import * as React from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type {
  CategoryCreatePayload,
  CategoryResponse,
} from "@/features/categories/types/category.types";

const categoryFormSchema = z.object({
  name: z
    .string()
    .trim()
    .min(1, "Category name is required")
    .max(120, "Category name must be 120 characters or less"),
  slug: z.string().trim().max(140, "Slug must be 140 characters or less").optional(),
  description: z
    .string()
    .trim()
    .max(2000, "Description must be 2000 characters or less")
    .optional(),
  parent_id: z.string().optional(),
  image_url: z
    .string()
    .trim()
    .max(500, "Image URL must be 500 characters or less")
    .refine(
      (val) => !val || val.startsWith("http://") || val.startsWith("https://"),
      "Image URL must start with http:// or https://",
    )
    .optional(),
  display_order: z.coerce
    .number()
    .int("Display order must be a whole number")
    .min(0, "Display order cannot be negative"),
  is_active: z.boolean(),
});

type CategoryFormValues = z.infer<typeof categoryFormSchema>;

interface CategoryFormProps {
  title: string;
  description: string;
  initialCategory?: CategoryResponse;
  parentOptions: CategoryResponse[];
  submitLabel: string;
  isSubmitting: boolean;
  serverError?: string | null;
  onSubmit: (payload: CategoryCreatePayload) => Promise<void>;
  onCancel: () => void;
}

export function CategoryForm({
  title,
  description,
  initialCategory,
  parentOptions,
  submitLabel,
  isSubmitting,
  serverError,
  onSubmit,
  onCancel,
}: CategoryFormProps): React.JSX.Element {
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<CategoryFormValues>({
    resolver: zodResolver(categoryFormSchema),
    defaultValues: {
      name: initialCategory?.name ?? "",
      slug: initialCategory?.slug ?? "",
      description: initialCategory?.description ?? "",
      parent_id: initialCategory?.parent_id ?? "",
      image_url: initialCategory?.image_url ?? "",
      display_order: initialCategory?.display_order ?? 0,
      is_active: initialCategory?.is_active ?? true,
    },
  });

  const selectableParents = React.useMemo(() => {
    return parentOptions.filter((cat) => cat.id !== initialCategory?.id);
  }, [parentOptions, initialCategory?.id]);

  const handleFormSubmit = async (values: CategoryFormValues): Promise<void> => {
    await onSubmit({
      name: values.name,
      slug: values.slug || null,
      description: values.description || null,
      parent_id: values.parent_id || null,
      image_url: values.image_url || null,
      display_order: values.display_order,
      is_active: values.is_active,
    });
  };

  return (
    <Card className="max-w-2xl">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>

      <CardContent>
        <form onSubmit={handleSubmit(handleFormSubmit)} className="space-y-5" noValidate>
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
              <Label htmlFor="cat-name">Category name *</Label>
              <Input
                id="cat-name"
                aria-invalid={Boolean(errors.name)}
                {...register("name")}
                placeholder="e.g., Electronics"
              />
              {errors.name ? (
                <p className="text-xs text-destructive">{errors.name.message}</p>
              ) : null}
            </div>

            <div className="space-y-2">
              <Label htmlFor="cat-slug">Slug (optional)</Label>
              <Input
                id="cat-slug"
                aria-invalid={Boolean(errors.slug)}
                {...register("slug")}
                placeholder="Auto-generated if blank"
              />
              {errors.slug ? (
                <p className="text-xs text-destructive">{errors.slug.message}</p>
              ) : null}
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="cat-description">Description</Label>
            <textarea
              id="cat-description"
              rows={3}
              {...register("description")}
              className="flex w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground focus-visible:border-accent"
              placeholder="Optional category description"
            />
            {errors.description ? (
              <p className="text-xs text-destructive">{errors.description.message}</p>
            ) : null}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-2">
              <Label htmlFor="cat-parent">Parent category</Label>
              <select
                id="cat-parent"
                {...register("parent_id")}
                className="flex h-10 w-full rounded-md border border-input bg-card px-3 py-2 text-sm text-foreground focus-visible:border-accent"
              >
                <option value="">None (Root category)</option>
                {selectableParents.map((cat) => (
                  <option key={cat.id} value={cat.id}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div className="space-y-2">
              <Label htmlFor="cat-order">Display order</Label>
              <Input
                id="cat-order"
                type="number"
                min={0}
                aria-invalid={Boolean(errors.display_order)}
                {...register("display_order")}
              />
              {errors.display_order ? (
                <p className="text-xs text-destructive">{errors.display_order.message}</p>
              ) : null}
            </div>
          </div>

          <div className="space-y-2">
            <Label htmlFor="cat-image-url">Image URL (optional)</Label>
            <Input
              id="cat-image-url"
              type="url"
              aria-invalid={Boolean(errors.image_url)}
              {...register("image_url")}
              placeholder="https://cdn.example.com/category.jpg"
            />
            {errors.image_url ? (
              <p className="text-xs text-destructive">{errors.image_url.message}</p>
            ) : null}
          </div>

          <div className="flex items-center gap-2.5">
            <input
              id="cat-active"
              type="checkbox"
              {...register("is_active")}
              className="h-4 w-4 rounded border-input accent-primary"
            />
            <Label htmlFor="cat-active">Category is active and visible</Label>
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
