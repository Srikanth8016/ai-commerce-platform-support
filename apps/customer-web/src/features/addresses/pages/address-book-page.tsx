import * as React from "react";
import { Link } from "react-router-dom";
import { Check, MapPin, Pencil, Plus, ShoppingBag, Trash2, X } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { SavedAddress } from "@/features/addresses/api/addresses-api";
import {
  useCreateAddress,
  useDeleteAddress,
  useSavedAddresses,
  useSetDefaultShippingAddress,
  useUpdateAddress,
} from "@/features/addresses/hooks/use-addresses";

interface AddressFormState {
  label: string;
  full_name: string;
  phone_number: string;
  line1: string;
  line2: string;
  city: string;
  state: string;
  postal_code: string;
  country: string;
  is_default_shipping: boolean;
}

const EMPTY_FORM: AddressFormState = {
  label: "Home",
  full_name: "",
  phone_number: "",
  line1: "",
  line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "US",
  is_default_shipping: false,
};

export function AddressBookPage(): React.JSX.Element {
  const addressesQuery = useSavedAddresses();
  const createMutation = useCreateAddress();
  const updateMutation = useUpdateAddress();
  const setDefaultMutation = useSetDefaultShippingAddress();
  const deleteMutation = useDeleteAddress();

  const [isFormOpen, setIsFormOpen] = React.useState(false);
  const [editingId, setEditingId] = React.useState<string | null>(null);
  const [form, setForm] = React.useState<AddressFormState>(EMPTY_FORM);
  const [formError, setFormError] = React.useState<string | null>(null);

  const addresses = addressesQuery.data?.items ?? [];

  function openNewForm(): void {
    setEditingId(null);
    setForm(EMPTY_FORM);
    setFormError(null);
    setIsFormOpen(true);
  }

  function openEditForm(addr: SavedAddress): void {
    setEditingId(addr.id);
    setForm({
      label: addr.label,
      full_name: addr.full_name,
      phone_number: addr.phone_number ?? "",
      line1: addr.line1,
      line2: addr.line2 ?? "",
      city: addr.city,
      state: addr.state,
      postal_code: addr.postal_code,
      country: addr.country,
      is_default_shipping: addr.is_default_shipping,
    });
    setFormError(null);
    setIsFormOpen(true);
  }

  async function handleSubmit(event: React.FormEvent): Promise<void> {
    event.preventDefault();
    setFormError(null);
    if (form.full_name.trim().length < 2 || form.line1.trim().length < 3) {
      setFormError("Please enter a recipient name and street address.");
      return;
    }
    if (!form.city.trim() || !form.state.trim() || !form.postal_code.trim()) {
      setFormError("City, state, and postal code are required.");
      return;
    }

    const payload = {
      label: form.label.trim() || "Home",
      full_name: form.full_name.trim(),
      phone_number: form.phone_number.trim() || null,
      line1: form.line1.trim(),
      line2: form.line2.trim() || null,
      city: form.city.trim(),
      state: form.state.trim(),
      postal_code: form.postal_code.trim(),
      country: form.country.trim().toUpperCase() || "US",
      is_default_shipping: form.is_default_shipping,
    };

    if (editingId) {
      await updateMutation.mutateAsync({ addressId: editingId, payload });
    } else {
      await createMutation.mutateAsync(payload);
    }
    setIsFormOpen(false);
    setEditingId(null);
    setForm(EMPTY_FORM);
  }

  const isSaving = createMutation.isPending || updateMutation.isPending;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-foreground sm:text-3xl">
            Address Book
          </h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Manage your saved delivery and billing addresses.
          </p>
        </div>

        <Button
          type="button"
          size="sm"
          onClick={() => (isFormOpen ? setIsFormOpen(false) : openNewForm())}
        >
          {isFormOpen ? (
            <>
              <X className="h-4 w-4" aria-hidden="true" />
              <span>Cancel</span>
            </>
          ) : (
            <>
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Add Address</span>
            </>
          )}
        </Button>
      </div>

      {isFormOpen ? (
        <Card>
          <CardHeader>
            <CardTitle className="text-lg">
              {editingId ? "Edit Saved Address" : "Add New Address"}
            </CardTitle>
            <CardDescription>
              Save a shipping or billing address for faster checkout.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              {formError ? (
                <p role="alert" className="text-sm font-medium text-destructive">
                  {formError}
                </p>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-3">
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Label</span>
                  <input
                    type="text"
                    aria-label="Label"
                    value={form.label}
                    onChange={(e) => setForm({ ...form, label: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Full Name</span>
                  <input
                    type="text"
                    aria-label="Full Name"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Phone (Optional)</span>
                  <input
                    type="text"
                    aria-label="Phone Number"
                    value={form.phone_number}
                    onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Address Line 1</span>
                  <input
                    type="text"
                    aria-label="Address Line 1"
                    value={form.line1}
                    onChange={(e) => setForm({ ...form, line1: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Address Line 2 (Optional)</span>
                  <input
                    type="text"
                    aria-label="Address Line 2"
                    value={form.line2}
                    onChange={(e) => setForm({ ...form, line2: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
              </div>

              <div className="grid gap-4 sm:grid-cols-4">
                <label className="space-y-1 text-sm">
                  <span className="font-medium">City</span>
                  <input
                    type="text"
                    aria-label="City"
                    value={form.city}
                    onChange={(e) => setForm({ ...form, city: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">State / Province</span>
                  <input
                    type="text"
                    aria-label="State"
                    value={form.state}
                    onChange={(e) => setForm({ ...form, state: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Postal Code</span>
                  <input
                    type="text"
                    aria-label="Postal Code"
                    value={form.postal_code}
                    onChange={(e) => setForm({ ...form, postal_code: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm"
                  />
                </label>
                <label className="space-y-1 text-sm">
                  <span className="font-medium">Country (2-letter)</span>
                  <input
                    type="text"
                    maxLength={2}
                    aria-label="Country"
                    value={form.country}
                    onChange={(e) => setForm({ ...form, country: e.target.value })}
                    className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm uppercase"
                  />
                </label>
              </div>

              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={form.is_default_shipping}
                  onChange={(e) =>
                    setForm({ ...form, is_default_shipping: e.target.checked })
                  }
                />
                <span>Set as default shipping address</span>
              </label>

              <div className="flex justify-end gap-2">
                <Button type="button" variant="outline" onClick={() => setIsFormOpen(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={isSaving}>
                  {isSaving ? "Saving..." : editingId ? "Save Changes" : "Save Address"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {addressesQuery.isLoading ? (
        <Card>
          <CardContent className="py-8 text-center text-sm text-muted-foreground">
            Loading saved addresses...
          </CardContent>
        </Card>
      ) : addressesQuery.isError ? (
        <Card>
          <CardContent className="flex items-center justify-between py-6 text-sm">
            <span className="text-destructive">Failed to load saved addresses.</span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => void addressesQuery.refetch()}
            >
              Retry
            </Button>
          </CardContent>
        </Card>
      ) : addresses.length === 0 ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-lg">
              <MapPin className="h-5 w-5 text-accent" aria-hidden="true" />
              <span>No saved addresses yet</span>
            </CardTitle>
            <CardDescription>
              Add a delivery address now or enter one directly at checkout.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-wrap gap-3">
            <Button type="button" size="sm" onClick={openNewForm}>
              <Plus className="h-4 w-4" aria-hidden="true" />
              <span>Add Address</span>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link to="/checkout">
                <ShoppingBag className="h-4 w-4" aria-hidden="true" />
                <span>Go to Checkout</span>
              </Link>
            </Button>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {addresses.map((addr) => (
            <Card key={addr.id}>
              <CardHeader className="pb-3">
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="text-base">{addr.label}</CardTitle>
                  {addr.is_default_shipping ? (
                    <Badge variant="outline" className="border-emerald-200 bg-emerald-50 text-emerald-700">
                      Default Shipping
                    </Badge>
                  ) : null}
                </div>
                <CardDescription>{addr.full_name}</CardDescription>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="space-y-0.5 text-muted-foreground">
                  <p className="text-foreground">{addr.line1}</p>
                  {addr.line2 ? <p>{addr.line2}</p> : null}
                  <p>
                    {addr.city}, {addr.state} {addr.postal_code}
                  </p>
                  <p>{addr.country}</p>
                  {addr.phone_number ? <p>{addr.phone_number}</p> : null}
                </div>
                <div className="flex flex-wrap gap-2">
                  {!addr.is_default_shipping ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={setDefaultMutation.isPending}
                      onClick={() => void setDefaultMutation.mutateAsync(addr.id)}
                    >
                      <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Set Default</span>
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    size="sm"
                    variant="outline"
                    onClick={() => openEditForm(addr)}
                  >
                    <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Edit</span>
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    disabled={deleteMutation.isPending}
                    onClick={() => void deleteMutation.mutateAsync(addr.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-destructive" aria-hidden="true" />
                    <span className="text-destructive">Delete</span>
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
