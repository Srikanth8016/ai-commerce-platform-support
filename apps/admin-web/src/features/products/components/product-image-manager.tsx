import * as React from "react";
import { ImagePlus, Info, Trash2 } from "lucide-react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  useAddProductImage,
  useDeleteProductImage,
} from "@/features/products/hooks/use-product-mutations";
import type { ProductImageResponse } from "@/features/products/types/product.types";
import { extractApiError } from "@/lib/api-client";

interface ProductImageManagerProps {
  productId: string;
  images: ProductImageResponse[];
}

export function ProductImageManager({
  productId,
  images,
}: ProductImageManagerProps): React.JSX.Element {
  const addImageMutation = useAddProductImage(productId);
  const deleteImageMutation = useDeleteProductImage(productId);

  const [imageUrl, setImageUrl] = React.useState("");
  const [altText, setAltText] = React.useState("");
  const [displayOrder, setDisplayOrder] = React.useState(0);
  const [isPrimary, setIsPrimary] = React.useState(false);
  const [urlError, setUrlError] = React.useState<string | null>(null);

  const handleAddImage = async (event: React.FormEvent): Promise<void> => {
    event.preventDefault();
    const trimmed = imageUrl.trim();
    if (!trimmed.startsWith("http://") && !trimmed.startsWith("https://")) {
      setUrlError("Image URL must start with http:// or https://");
      return;
    }
    setUrlError(null);
    try {
      await addImageMutation.mutateAsync({
        image_url: trimmed,
        alt_text: altText.trim() || null,
        display_order: Math.max(0, Number(displayOrder) || 0),
        is_primary: isPrimary,
      });
      toast.success("Product image added.");
      setImageUrl("");
      setAltText("");
      setDisplayOrder(0);
      setIsPrimary(false);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  const handleDeleteImage = async (imageId: string): Promise<void> => {
    try {
      await deleteImageMutation.mutateAsync(imageId);
      toast.success("Product image removed.");
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">Product Images</CardTitle>
        <CardDescription>
          Manage image URLs via POST/DELETE /api/v1/products/{productId}/images
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-5">
        <div className="flex items-start gap-2 rounded-lg border border-border bg-muted/40 p-3 text-xs text-muted-foreground">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" aria-hidden="true" />
          <span>
            The backend currently accepts external HTTP/HTTPS image URLs only (direct file
            upload / object storage is not enabled in the API).
          </span>
        </div>

        <form onSubmit={handleAddImage} className="grid gap-3 sm:grid-cols-2" noValidate>
          <div className="space-y-1.5 sm:col-span-2">
            <Label htmlFor="prod-img-url">Image URL *</Label>
            <Input
              id="prod-img-url"
              type="url"
              value={imageUrl}
              onChange={(e) => setImageUrl(e.target.value)}
              placeholder="https://cdn.example.com/product.jpg"
              aria-invalid={Boolean(urlError)}
            />
            {urlError ? <p className="text-xs text-destructive">{urlError}</p> : null}
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prod-img-alt">Alt text</Label>
            <Input
              id="prod-img-alt"
              value={altText}
              onChange={(e) => setAltText(e.target.value)}
              placeholder="Front product view"
            />
          </div>

          <div className="space-y-1.5">
            <Label htmlFor="prod-img-order">Display order</Label>
            <Input
              id="prod-img-order"
              type="number"
              min={0}
              value={displayOrder}
              onChange={(e) => setDisplayOrder(Number(e.target.value))}
            />
          </div>

          <div className="flex items-center justify-between gap-3 sm:col-span-2">
            <label className="flex items-center gap-2 text-sm text-foreground">
              <input
                type="checkbox"
                checked={isPrimary}
                onChange={(e) => setIsPrimary(e.target.checked)}
                className="h-4 w-4 rounded border-input accent-primary"
              />
              <span>Set as primary image</span>
            </label>

            <Button type="submit" size="sm" disabled={addImageMutation.isPending}>
              <ImagePlus className="h-4 w-4" aria-hidden="true" />
              <span>{addImageMutation.isPending ? "Adding..." : "Add Image URL"}</span>
            </Button>
          </div>
        </form>

        {images.length === 0 ? (
          <p className="text-sm text-muted-foreground">No images attached yet.</p>
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2">
            {images.map((img) => (
              <li
                key={img.id}
                className="flex items-center justify-between gap-3 rounded-lg border border-border p-3"
              >
                <div className="flex min-w-0 items-center gap-3">
                  <img
                    src={img.image_url}
                    alt={img.alt_text ?? "Product image"}
                    className="h-12 w-12 shrink-0 rounded-md border border-border object-cover"
                  />
                  <div className="min-w-0 space-y-1">
                    <p className="truncate text-xs font-medium text-foreground">
                      {img.alt_text || img.image_url}
                    </p>
                    <div className="flex items-center gap-1.5">
                      {img.is_primary ? <Badge variant="success">Primary</Badge> : null}
                      <span className="text-xs text-muted-foreground">
                        Order: {img.display_order}
                      </span>
                    </div>
                  </div>
                </div>

                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  disabled={deleteImageMutation.isPending}
                  onClick={() => void handleDeleteImage(img.id)}
                  aria-label="Remove product image"
                  className="text-destructive hover:bg-red-50"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </Button>
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}
