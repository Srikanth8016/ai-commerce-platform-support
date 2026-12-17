import * as React from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, ArrowLeft } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { ProductForm } from "@/features/products/components/product-form";
import { ProductImageManager } from "@/features/products/components/product-image-manager";
import { useProductDetail } from "@/features/products/hooks/use-product-detail";
import { useUpdateProduct } from "@/features/products/hooks/use-product-mutations";
import type { ProductCreatePayload } from "@/features/products/types/product.types";
import { extractApiError } from "@/lib/api-client";

export function EditProductPage(): React.JSX.Element {
  const { productId = "" } = useParams<{ productId: string }>();
  const navigate = useNavigate();

  const detailQuery = useProductDetail(productId);
  const categoriesQuery = useCategories(true);
  const updateMutation = useUpdateProduct(productId);
  const [serverError, setServerError] = React.useState<string | null>(null);

  const handleUpdate = async (payload: ProductCreatePayload): Promise<void> => {
    setServerError(null);
    try {
      const updated = await updateMutation.mutateAsync(payload);
      toast.success(`Product "${updated.name}" updated.`);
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

      {detailQuery.isLoading ? (
        <div className="space-y-4">
          <Skeleton className="h-10 w-64" />
          <Skeleton className="h-96 w-full" />
        </div>
      ) : detailQuery.isError || !detailQuery.data ? (
        <div className="flex items-center gap-2 rounded-xl border border-destructive/30 bg-red-50/60 p-4 text-sm text-destructive">
          <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>Product not found or failed to load.</span>
        </div>
      ) : (
        <div className="space-y-6">
          <ProductForm
            title={`Edit ${detailQuery.data.name}`}
            description={`SKU: ${detailQuery.data.sku} · Update pricing, status, description, and categories.`}
            initialProduct={detailQuery.data}
            categories={categoriesQuery.data ?? []}
            submitLabel="Save Changes"
            isSubmitting={updateMutation.isPending}
            serverError={serverError}
            onSubmit={handleUpdate}
            onCancel={() => navigate("/products")}
          />

          <ProductImageManager
            productId={detailQuery.data.id}
            images={detailQuery.data.images}
          />
        </div>
      )}
    </div>
  );
}
