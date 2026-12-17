import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useRoutes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { adminRoutes } from "@/app/router";
import * as authApi from "@/features/auth/api/auth.api";
import { AuthProvider } from "@/features/auth/hooks/use-auth";
import type { UserProfile } from "@/features/auth/types/auth.types";
import * as returnsApi from "@/features/returns/api/returns-api";
import type { ReturnRequestResponse } from "@/features/returns/types/return.types";
import * as reviewsApi from "@/features/reviews/api/reviews-api";
import type { AdminReviewResponse } from "@/features/reviews/types/review.types";
import { tokenStore } from "@/lib/api-client";

vi.mock("@/features/auth/api/auth.api", () => ({
  loginRequest: vi.fn(),
  logoutRequest: vi.fn(),
  logoutAllRequest: vi.fn(),
  getMeRequest: vi.fn(),
  verifyAdminAccessRequest: vi.fn(),
}));

vi.mock("@/features/returns/api/returns-api", () => ({
  listAdminReturnsRequest: vi.fn(),
  getAdminReturnRequest: vi.fn(),
  approveReturnRequest: vi.fn(),
  rejectReturnRequest: vi.fn(),
  receiveReturnRequest: vi.fn(),
  inspectReturnRequest: vi.fn(),
  completeReturnRequest: vi.fn(),
  issueRefundForReturnRequest: vi.fn(),
}));

vi.mock("@/features/reviews/api/reviews-api", () => ({
  listAdminReviewsRequest: vi.fn(),
  getAdminReviewRequest: vi.fn(),
  approveReviewRequest: vi.fn(),
  rejectReviewRequest: vi.fn(),
  hideReviewRequest: vi.fn(),
  restoreReviewRequest: vi.fn(),
  listReviewReportsRequest: vi.fn(),
  resolveReviewReportRequest: vi.fn(),
}));

const fullAdmin: UserProfile = {
  id: "admin-1",
  email: "admin@example.com",
  first_name: "Maya",
  last_name: "Lin",
  phone_number: null,
  is_active: true,
  is_verified: true,
  roles: ["admin"],
  permissions: [
    "admin:dashboard:read",
    "returns:read",
    "returns:manage",
    "refunds:issue",
    "reviews:read",
    "reviews:moderate",
    "orders:read",
  ],
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

const readOnlyUser: UserProfile = {
  ...fullAdmin,
  id: "reader-1",
  permissions: ["admin:dashboard:read", "returns:read", "reviews:read"],
};

const sampleReturn: ReturnRequestResponse = {
  id: "ret-1",
  return_number: "RET-2026-0001",
  order_id: "ord-11111111-2222",
  user_id: "cust-1",
  status: "requested",
  return_reason: "defective",
  customer_description: "Left speaker crackles",
  return_carrier_code: null,
  return_tracking_number: null,
  return_shipment_reference: null,
  requested_at: "2026-12-17T08:00:00Z",
  approved_at: null,
  rejected_at: null,
  received_at: null,
  inspected_at: null,
  completed_at: null,
  rejection_reason: null,
  created_at: "2026-12-17T08:00:00Z",
  updated_at: "2026-12-17T08:00:00Z",
  items: [
    {
      id: "ri-1",
      order_item_id: "oi-1",
      quantity_requested: 1,
      quantity_approved: 0,
      quantity_received: 0,
      quantity_accepted: 0,
      quantity_rejected: 0,
      quantity_restocked: 0,
      condition: null,
      inspection_notes: null,
      created_at: "2026-12-17T08:00:00Z",
      updated_at: "2026-12-17T08:00:00Z",
    },
  ],
  status_history: [
    {
      id: "rh-1",
      return_request_id: "ret-1",
      previous_status: null,
      new_status: "requested",
      reason: "Customer submitted return",
      notes: null,
      changed_by: "cust-1",
      created_at: "2026-12-17T08:00:00Z",
    },
  ],
};

const sampleReview: AdminReviewResponse = {
  id: "rev-1",
  product_id: "prod-1",
  user_id: "cust-1",
  order_item_id: "oi-1",
  rating: 5,
  title: "Great sound quality",
  comment: "Very comfortable and crisp audio.",
  is_verified_purchase: true,
  helpful_count: 4,
  unhelpful_count: 0,
  moderation_status: "pending",
  is_visible: false,
  is_deleted: false,
  reported_count: 1,
  created_at: "2026-12-17T08:00:00Z",
  updated_at: "2026-12-17T08:00:00Z",
  moderation_history: [],
};

function RoutesHarness(): React.JSX.Element | null {
  return useRoutes(adminRoutes);
}

function renderRoute(initialPath: string): void {
  const queryClient = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  });

  render(
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <RoutesHarness />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe("Admin Returns & Reviews Moderation (Phase 5.7)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    tokenStore.setTokens("acc-admin", "ref-admin");
    vi.mocked(authApi.getMeRequest).mockResolvedValue(fullAdmin);
  });

  it("renders returns list, filters by status, approves return, and issues refund when eligible", async () => {
    const user = userEvent.setup();
    vi.mocked(returnsApi.listAdminReturnsRequest).mockResolvedValue({
      items: [sampleReturn],
      total: 1,
      limit: 20,
      offset: 0,
    });

    renderRoute("/returns");
    expect(
      await screen.findByRole("heading", { name: /returns management/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("RET-2026-0001")).length).toBeGreaterThanOrEqual(1);

    await user.selectOptions(screen.getByLabelText(/filter by return status/i), "requested");
    await waitFor(() => {
      expect(returnsApi.listAdminReturnsRequest).toHaveBeenCalledWith(
        expect.objectContaining({ status: "requested" }),
      );
    });

    // Return details -> approve
    cleanup();
    vi.mocked(returnsApi.getAdminReturnRequest).mockResolvedValueOnce(sampleReturn);
    vi.mocked(returnsApi.approveReturnRequest).mockResolvedValueOnce({
      ...sampleReturn,
      status: "approved",
    });

    renderRoute("/returns/ret-1");
    expect(await screen.findByText(/left speaker crackles/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /approve return/i }));
    await waitFor(() => {
      expect(returnsApi.approveReturnRequest).toHaveBeenCalledWith(
        "ret-1",
        expect.any(Object),
      );
    });

    // Return in approved_for_refund -> issue refund
    cleanup();
    vi.mocked(returnsApi.getAdminReturnRequest).mockResolvedValueOnce({
      ...sampleReturn,
      status: "approved_for_refund",
    });
    vi.mocked(returnsApi.issueRefundForReturnRequest).mockResolvedValueOnce({
      id: "ref-1",
      refund_number: "REF-2026-0009",
      order_id: sampleReturn.order_id,
      payment_id: "pay-1",
      return_request_id: "ret-1",
      user_id: "cust-1",
      provider: "sandbox",
      provider_refund_id: "sbx_ref_9",
      amount: "199.00",
      currency: "USD",
      status: "succeeded",
      reason: "Inspected return",
      failure_code: null,
      failure_message: null,
      requested_at: "2026-12-17T09:00:00Z",
      processed_at: "2026-12-17T09:01:00Z",
      created_at: "2026-12-17T09:00:00Z",
      updated_at: "2026-12-17T09:01:00Z",
      transactions: [],
    });

    renderRoute("/returns/ret-1");
    await user.click(
      await screen.findByRole("button", { name: /issue backend-calculated refund/i }),
    );
    await user.click(await screen.findByRole("button", { name: /^issue refund$/i }));
    await waitFor(() => {
      expect(returnsApi.issueRefundForReturnRequest).toHaveBeenCalledWith(
        "ret-1",
        expect.objectContaining({ idempotency_key: expect.any(String) }),
      );
    });
  });

  it("renders reviews list, moderates review, and resolves reported reviews", async () => {
    const user = userEvent.setup();
    vi.mocked(reviewsApi.listAdminReviewsRequest).mockResolvedValue({
      items: [sampleReview],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });

    renderRoute("/reviews");
    expect(
      await screen.findByRole("heading", { name: /product reviews moderation/i }),
    ).toBeInTheDocument();
    expect((await screen.findAllByText("Great sound quality")).length).toBeGreaterThanOrEqual(1);

    // Review detail -> approve
    cleanup();
    vi.mocked(reviewsApi.getAdminReviewRequest).mockResolvedValueOnce(sampleReview);
    vi.mocked(reviewsApi.approveReviewRequest).mockResolvedValueOnce({
      ...sampleReview,
      moderation_status: "approved",
      is_visible: true,
    });

    renderRoute("/reviews/rev-1");
    expect(await screen.findByText(/verified purchase/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /approve review/i }));
    await waitFor(() => {
      expect(reviewsApi.approveReviewRequest).toHaveBeenCalledWith(
        "rev-1",
        expect.any(Object),
      );
    });

    // Reported reviews -> resolve
    cleanup();
    vi.mocked(reviewsApi.listReviewReportsRequest).mockResolvedValueOnce({
      items: [
        {
          id: "rep-1",
          review_id: "rev-1",
          reported_by: "cust-2",
          reason: "spam",
          description: "Promotional link",
          status: "pending",
          reviewed_by: null,
          reviewed_at: null,
          resolution_notes: null,
          created_at: "2026-12-17T08:30:00Z",
        },
      ],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.mocked(reviewsApi.resolveReviewReportRequest).mockResolvedValueOnce({
      id: "rep-1",
      review_id: "rev-1",
      reported_by: "cust-2",
      reason: "spam",
      description: "Promotional link",
      status: "dismissed",
      reviewed_by: "admin-1",
      reviewed_at: "2026-12-17T09:00:00Z",
      resolution_notes: null,
      created_at: "2026-12-17T08:30:00Z",
    });

    renderRoute("/reviews/reported");
    expect(await screen.findByText("Promotional link")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^dismiss$/i }));
    await waitFor(() => {
      expect(reviewsApi.resolveReviewReportRequest).toHaveBeenCalledWith("rep-1", {
        status: "dismissed",
      });
    });
  });

  it("hides write actions without returns:manage or reviews:moderate", async () => {
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(readOnlyUser);
    vi.mocked(returnsApi.getAdminReturnRequest).mockResolvedValueOnce(sampleReturn);

    renderRoute("/returns/ret-1");
    expect(await screen.findByText(/left speaker crackles/i)).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /approve return/i }),
    ).not.toBeInTheDocument();

    cleanup();
    vi.mocked(authApi.getMeRequest).mockResolvedValueOnce(readOnlyUser);
    vi.mocked(reviewsApi.getAdminReviewRequest).mockResolvedValueOnce(sampleReview);

    renderRoute("/reviews/rev-1");
    expect(await screen.findByText("Great sound quality")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /approve review/i }),
    ).not.toBeInTheDocument();
  });
});
