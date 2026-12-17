import * as React from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { ProductForm } from "@/features/products/components/product-form";
import { useCreateProduct } from "@/features/products/hooks/use-product-mutations";
import type { ProductCreatePayload } from "@/features/products/types/product.types";
import { extractApiError } from "@/lib/api-client";

export function CreateProductPage(): React.JSX.Element {
  const navigate = useNavigate();
  const categoriesQuery = useCategories(true);
  const createMutation = useCreateProduct();
  const [serverError, setServerError] = React.useState<string | null>(null);

  const handleCreate = async (payload: ProductCreatePayload): Promise<void> => {
    setServerError(null);
    try {
      const created = await createMutation.mutateAsync(payload);
      toast.success(`Product "${created.name}" created.`);
      navigate(`/products/${created.id}/edit`, { replace: true });
    } catch (error) {
      setServerError(extractApiError(error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <Button asChild variant="ghost" size="sm" className="-ml-2 mb-2">
          <Link to="/products">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            <span>Back to Products</span>
          </Link>
        </Button>
      </div>

      <ProductForm
        title="Create Product"
        description="Add a new product to the catalog. You can attach image URLs after saving."
        categories={categoriesQuery.data ?? []}
        submitLabel="Create Product"
        isSubmitting={createMutation.isPending}
        serverError={serverError}
        onSubmit={handleCreate}
        onCancel={() => navigate("/products")}
      />
    </div>
  );
}
