import * as React from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Plus, RefreshCw, Search, X } from "lucide-react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/features/auth/hooks/use-auth";
import { CategoriesTable } from "@/features/categories/components/categories-table";
import { useCategories } from "@/features/categories/hooks/use-categories";
import { useDeleteCategory } from "@/features/categories/hooks/use-category-mutations";
import type { CategoryResponse } from "@/features/categories/types/category.types";
import { extractApiError } from "@/lib/api-client";

export function CategoriesPage(): React.JSX.Element {
  const { user } = useAuth();
  const canManage = Boolean(user?.roles.includes("admin"));

  const [search, setSearch] = React.useState("");
  const [includeInactive, setIncludeInactive] = React.useState(true);
  const [pendingDelete, setPendingDelete] = React.useState<CategoryResponse | null>(null);

  const categoriesQuery = useCategories(includeInactive);
  const deleteMutation = useDeleteCategory();

  const filteredCategories = React.useMemo(() => {
    const items = categoriesQuery.data ?? [];
    const term = search.trim().toLowerCase();
    if (!term) {
      return items;
    }
    return items.filter(
      (cat) =>
        cat.name.toLowerCase().includes(term) ||
        cat.slug.toLowerCase().includes(term),
    );
  }, [categoriesQuery.data, search]);

  const handleConfirmDelete = async (): Promise<void> => {
    if (!pendingDelete) return;
    try {
      const result = await deleteMutation.mutateAsync(pendingDelete.id);
      toast.success(result.message);
      setPendingDelete(null);
    } catch (error) {
      toast.error(extractApiError(error).message);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-border pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Categories
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage product taxonomy, parent hierarchies, and category visibility.
          </p>
        </div>

        {canManage ? (
          <Button asChild>
            <Link to="/categories/new">
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>New Category</span>
            </Link>
          </Button>
        ) : null}
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative flex-1 sm:max-w-sm">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search categories by name or slug..."
            aria-label="Search categories"
            className="pl-9 pr-9"
          />
          {search ? (
            <button
              type="button"
              onClick={() => setSearch("")}
              aria-label="Clear category search"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 text-muted-foreground hover:text-foreground"
            >
              <X className="h-4 w-4" />
            </button>
          ) : null}
        </div>

        <label className="flex items-center gap-2 text-sm text-foreground">
          <input
            type="checkbox"
            checked={includeInactive}
            onChange={(event) => setIncludeInactive(event.target.checked)}
            className="h-4 w-4 rounded border-input accent-primary"
          />
          <span>Include inactive categories</span>
        </label>
      </div>

      {categoriesQuery.isError ? (
        <div className="flex flex-col items-start gap-3 rounded-xl border border-destructive/30 bg-red-50/60 p-6 text-sm text-destructive">
          <div className="flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>Failed to load categories.</span>
          </div>
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void categoriesQuery.refetch()}
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Retry</span>
          </Button>
        </div>
      ) : (
        <CategoriesTable
          categories={filteredCategories}
          allCategories={categoriesQuery.data ?? []}
          isLoading={categoriesQuery.isLoading}
          canManage={canManage}
          onDeleteRequest={setPendingDelete}
        />
      )}

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        onOpenChange={(open) => {
          if (!open) setPendingDelete(null);
        }}
        title="Delete or deactivate category"
        description={
          pendingDelete
            ? `Are you sure you want to remove "${pendingDelete.name}"? If the category has products or child categories, the backend will safely deactivate it instead of deleting.`
            : ""
        }
        confirmLabel="Remove Category"
        isPending={deleteMutation.isPending}
        onConfirm={handleConfirmDelete}
      />
    </div>
  );
}
