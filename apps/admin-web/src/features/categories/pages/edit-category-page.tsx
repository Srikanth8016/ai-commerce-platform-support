import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CategoryForm } from "@/features/categories/components/category-form";
import {
  useCategories,
  useCategoryDetail,
} from "@/features/categories/hooks/use-categories";
import { useUpdateCategory } from "@/features/categories/hooks/use-category-mutations";
import type { CategoryCreatePayload } from "@/features/categories/types/category.types";
import { extractApiError } from "@/lib/api-client";

export function EditCategoryPage(): React.JSX.Element {
  const { categoryId = "" } = useParams<{ categoryId: string }>();
  const navigate = useNavigate();

  const detailQuery = useCategoryDetail(categoryId);
  const categoriesQuery = useCategories(true);
  const updateMutation = useUpdateCategory(categoryId);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const handleUpdate = async (payload: CategoryCreatePayload): Promise<void> => {
    setServerError(null);
    try {
      const updated = await updateMutation.mutateAsync(payload);
      toast.success(`Category "${updated.name}" updated.`);
      navigate("/categories");
    } catch (error) {
      setServerError(extractApiError(error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/categories">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Categories</span>
          </Link>
        </Button>
      </div>

      {detailQuery.isLoading ? (
        <div className="max-w-2xl space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-64 w-full" />
        </div>
      ) : detailQuery.isError || !detailQuery.data ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Category not found or failed to load.</span>
        </div>
      ) : (
        <CategoryForm
          title={`Edit ${detailQuery.data.name}`}
          description="Update category details, parent assignment, and visibility."
          initialCategory={detailQuery.data}
          parentOptions={categoriesQuery.data ?? []}
          submitLabel="Save Changes"
          isSubmitting={updateMutation.isPending}
          serverError={serverError}
          onSubmit={handleUpdate}
          onCancel={() => navigate("/categories")}
        />
      )}
    </div>
  );
}
