import * as React from "react";
import { Link } from "react-router-dom";
import { Edit, FolderTree, Trash2 } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { CategoryResponse } from "@/features/categories/types/category.types";
import { formatDate } from "@/lib/utils";

interface CategoriesTableProps {
  categories: CategoryResponse[];
  allCategories: CategoryResponse[];
  isLoading: boolean;
  canManage: boolean;
  onDeleteRequest: (category: CategoryResponse) => void;
}

export function CategoriesTable({
  categories,
  allCategories,
  isLoading,
  canManage,
  onDeleteRequest,
}: CategoriesTableProps): React.JSX.Element {
  const categoryNameById = React.useMemo(() => {
    return new Map(allCategories.map((cat) => [cat.id, cat.name]));
  }, [allCategories]);

  if (isLoading) {
    return (
      <div className="space-y-3" aria-label="Loading categories">
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-12 w-full" />
        <Skeleton className="h-12 w-full" />
      </div>
    );
  }

  if (categories.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-border bg-card py-12 text-center">
        <FolderTree className="mb-3 h-10 w-10 text-muted-foreground/60" aria-hidden="true" />
        <p className="text-base font-semibold text-foreground">No categories found</p>
        <p className="mt-1 text-sm text-muted-foreground">
          Try clearing your search filter or create a new category.
        </p>
      </div>
    );
  }

  return (
    <>
      {/* Mobile cards */}
      <div className="space-y-3 md:hidden">
        {categories.map((category) => (
          <div
            key={category.id}
            className="space-y-3 rounded-xl border border-border bg-card p-4 shadow-xs"
          >
            <div className="flex items-start justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate font-semibold text-foreground">{category.name}</p>
                <p className="truncate font-mono text-xs text-muted-foreground">
                  /{category.slug}
                </p>
              </div>
              <Badge variant={category.is_active ? "success" : "secondary"}>
                {category.is_active ? "Active" : "Inactive"}
              </Badge>
            </div>

            {category.parent_id ? (
              <p className="text-xs text-muted-foreground">
                Parent: {categoryNameById.get(category.parent_id) ?? "Unknown"}
              </p>
            ) : null}

            <div className="flex items-center justify-between gap-2 pt-1 text-xs text-muted-foreground">
              <span>Order: {category.display_order}</span>
              <span>{formatDate(category.created_at)}</span>
            </div>

            {canManage ? (
              <div className="flex items-center gap-2 border-t border-border pt-3">
                <Button asChild variant="outline" size="sm" className="flex-1">
                  <Link to={`/categories/${category.id}/edit`}>
                    <Edit className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Edit</span>
                  </Link>
                </Button>
                <Button
                  type="button"
                  variant="destructive"
                  size="sm"
                  onClick={() => onDeleteRequest(category)}
                  aria-label={`Delete or deactivate ${category.name}`}
                >
                  <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </div>
            ) : null}
          </div>
        ))}
      </div>

      {/* Desktop table */}
      <div className="hidden overflow-x-auto rounded-xl border border-border bg-card md:block">
        <table className="w-full border-collapse text-left text-sm">
          <thead>
            <tr className="border-b border-border bg-muted/40 text-xs font-medium text-muted-foreground">
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Slug</th>
              <th className="px-4 py-3">Parent</th>
              <th className="px-4 py-3">Order</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Created</th>
              {canManage ? <th className="px-4 py-3 text-right">Actions</th> : null}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {categories.map((category) => (
              <tr key={category.id} className="hover:bg-muted/30">
                <td className="px-4 py-3 font-medium text-foreground">
                  <div>
                    <p>{category.name}</p>
                    {category.description ? (
                      <p className="line-clamp-1 text-xs text-muted-foreground">
                        {category.description}
                      </p>
                    ) : null}
                  </div>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-muted-foreground">
                  {category.slug}
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {category.parent_id
                    ? categoryNameById.get(category.parent_id) ?? "—"
                    : "Root"}
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {category.display_order}
                </td>
                <td className="px-4 py-3">
                  <Badge variant={category.is_active ? "success" : "secondary"}>
                    {category.is_active ? "Active" : "Inactive"}
                  </Badge>
                </td>
                <td className="px-4 py-3 text-muted-foreground">
                  {formatDate(category.created_at)}
                </td>
                {canManage ? (
                  <td className="px-4 py-3 text-right">
                    <div className="inline-flex items-center gap-2">
                      <Button asChild variant="outline" size="sm">
                        <Link to={`/categories/${category.id}/edit`}>
                          <Edit className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Edit</span>
                        </Link>
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        className="text-destructive hover:bg-red-50 hover:text-destructive"
                        onClick={() => onDeleteRequest(category)}
                        aria-label={`Delete or deactivate ${category.name}`}
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                      </Button>
                    </div>
                  </td>
                ) : null}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
