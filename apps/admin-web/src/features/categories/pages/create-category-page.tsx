import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { CategoryForm } from "@/features/categories/components/category-form";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { useCreateCategory } from "@/features/categories/hooks/use-category-mutations";
import type { CategoryCreatePayload } from "@/features/categories/types/category.types";
import { extractApiError } from "@/lib/api-client";

export function CreateCategoryPage(): React.JSX.Element {
  const navigate = useNavigate();
  const categoriesQuery = useCategories(true);
  const createMutation = useCreateCategory();
  const [serverError, setServerError] = React.useState<string | null>(null);

  const handleCreate = async (payload: CategoryCreatePayload): Promise<void> => {
    setServerError(null);
    try {
      const created = await createMutation.mutateAsync(payload);
      toast.success(`Category "${created.name}" created.`);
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

      <CategoryForm
        title="Create Category"
        description="Add a new product category to the catalog taxonomy."
        parentOptions={categoriesQuery.data ?? []}
        submitLabel="Create Category"
        isSubmitting={createMutation.isPending}
        serverError={serverError}
        onSubmit={handleCreate}
        onCancel={() => navigate("/categories")}
      />
    </div>
  );
}
