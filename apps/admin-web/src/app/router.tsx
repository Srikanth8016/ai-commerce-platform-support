import { createBrowserRouter, type RouteObject } from "react-router-dom";

import { AdminShell } from "@/components/layout/admin-shell";
import {
  AdminProtectedRoute,
  GuestOnlyRoute,
} from "@/features/auth/components/route-guards";
import { AiInsightsPage } from "@/features/analytics/pages/ai-insights-page";
import { AnalyticsPage } from "@/features/analytics/pages/analytics-page";
import { AdminLoginPage } from "@/features/auth/pages/login-page";
import { CategoriesPage } from "@/features/categories/pages/categories-page";
import { CreateCategoryPage } from "@/features/categories/pages/create-category-page";
import { EditCategoryPage } from "@/features/categories/pages/edit-category-page";
import { CustomerDetailsPage } from "@/features/customers/pages/customer-details-page";
import { CustomersPage } from "@/features/customers/pages/customers-page";
import { InventoryDetailPage } from "@/features/inventory/pages/inventory-detail-page";
import { InventoryPage } from "@/features/inventory/pages/inventory-page";
import { LowStockPage } from "@/features/inventory/pages/low-stock-page";
import { OrderDetailsPage } from "@/features/orders/pages/order-details-page";
import { OrdersPage } from "@/features/orders/pages/orders-page";
import { PaymentDetailsPage } from "@/features/payments/pages/payment-details-page";
import { PaymentsPage } from "@/features/payments/pages/payments-page";
import { RefundDetailsPage } from "@/features/refunds/pages/refund-details-page";
import { RefundsPage } from "@/features/refunds/pages/refunds-page";
import { ReturnDetailsPage } from "@/features/returns/pages/return-details-page";
import { ReturnsPage } from "@/features/returns/pages/returns-page";
import { ReportedReviewsPage } from "@/features/reviews/pages/reported-reviews-page";
import { ReviewDetailsPage } from "@/features/reviews/pages/review-details-page";
import { ReviewsPage } from "@/features/reviews/pages/reviews-page";
import { SupportTicketDetailPage } from "@/features/support/pages/support-ticket-detail-page";
import { SupportTicketsPage } from "@/features/support/pages/support-tickets-page";
import { NotFoundPage } from "@/features/dashboard/pages/not-found-page";
import { OverviewPage } from "@/features/dashboard/pages/overview-page";
import { CreateProductPage } from "@/features/products/pages/create-product-page";
import { EditProductPage } from "@/features/products/pages/edit-product-page";
import { ProductsPage } from "@/features/products/pages/products-page";

export const adminRoutes: RouteObject[] = [
  {
    element: <GuestOnlyRoute />,
    children: [{ path: "/login", element: <AdminLoginPage /> }],
  },
  {
    element: <AdminProtectedRoute requiredPermission="admin:dashboard:read" />,
    children: [
      {
        element: <AdminShell />,
        children: [
          { path: "/", element: <OverviewPage /> },
          { path: "/dashboard", element: <OverviewPage /> },
          { path: "/analytics", element: <AnalyticsPage /> },
          { path: "/ai-insights", element: <AiInsightsPage /> },
          { path: "/products", element: <ProductsPage /> },
          { path: "/products/new", element: <CreateProductPage /> },
          { path: "/products/:productId/edit", element: <EditProductPage /> },
          { path: "/categories", element: <CategoriesPage /> },
          { path: "/categories/new", element: <CreateCategoryPage /> },
          { path: "/categories/:categoryId/edit", element: <EditCategoryPage /> },
          {
            element: <AdminProtectedRoute requiredPermission="inventory:read" />,
            children: [
              { path: "/inventory", element: <InventoryPage /> },
              { path: "/inventory/low-stock", element: <LowStockPage /> },
              { path: "/inventory/:inventoryId", element: <InventoryDetailPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="orders:read" />,
            children: [
              { path: "/orders", element: <OrdersPage /> },
              { path: "/orders/:orderId", element: <OrderDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="admin:users:manage" />,
            children: [
              { path: "/customers", element: <CustomersPage /> },
              { path: "/customers/:customerId", element: <CustomerDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="payments:read" />,
            children: [
              { path: "/payments", element: <PaymentsPage /> },
              { path: "/payments/:paymentId", element: <PaymentDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="refunds:read" />,
            children: [
              { path: "/refunds", element: <RefundsPage /> },
              { path: "/refunds/:refundId", element: <RefundDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="returns:read" />,
            children: [
              { path: "/returns", element: <ReturnsPage /> },
              { path: "/returns/:returnId", element: <ReturnDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="reviews:read" />,
            children: [
              { path: "/reviews", element: <ReviewsPage /> },
              { path: "/reviews/reported", element: <ReportedReviewsPage /> },
              { path: "/reviews/:reviewId", element: <ReviewDetailsPage /> },
            ],
          },
          {
            element: <AdminProtectedRoute requiredPermission="support:ticket:read" />,
            children: [
              { path: "/support", element: <SupportTicketsPage /> },
              { path: "/support/:ticketId", element: <SupportTicketDetailPage /> },
            ],
          },
          { path: "*", element: <NotFoundPage /> },
        ],
      },
    ],
  },
];

export const router = createBrowserRouter(adminRoutes);
