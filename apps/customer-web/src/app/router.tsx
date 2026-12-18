import { createBrowserRouter, Navigate, type RouteObject } from "react-router-dom";

import { AccountLayout } from "@/components/layout/account-layout";
import { AppShell } from "@/components/layout/app-shell";
import { AccountSettingsPage } from "@/features/account-settings/pages/account-settings-page";
import { AddressBookPage } from "@/features/addresses/pages/address-book-page";
import { AssistantPage } from "@/features/ai-assistant/pages/assistant-page";
import { GuestOnlyRoute, ProtectedRoute } from "@/features/auth/components/route-guards";
import { ForgotPasswordPage } from "@/features/auth/pages/ForgotPasswordPage";
import { LoginPage } from "@/features/auth/pages/LoginPage";
import { RegisterPage } from "@/features/auth/pages/RegisterPage";
import { ResetPasswordPage } from "@/features/auth/pages/ResetPasswordPage";
import { CartPage } from "@/features/cart/pages/cart-page";
import { CheckoutPage } from "@/features/checkout/pages/checkout-page";
import { HomePage } from "@/features/home/pages/home-page";
import { OrderConfirmationPage } from "@/features/orders/pages/order-confirmation-page";
import { OrderDetailsPage } from "@/features/orders/pages/order-details-page";
import { OrderHistoryPage } from "@/features/orders/pages/order-history-page";
import { OrderTrackingPage } from "@/features/orders/pages/order-tracking-page";
import { ProductDetailPage } from "@/features/products/pages/product-detail-page";
import { ProductListPage } from "@/features/products/pages/product-list-page";
import { AccountPage } from "@/features/profile/pages/AccountPage";
import { ProfilePage } from "@/features/profile/pages/ProfilePage";
import { CreateReturnPage } from "@/features/returns/pages/create-return-page";
import { ReturnDetailsPage } from "@/features/returns/pages/return-details-page";
import { ReturnsPage } from "@/features/returns/pages/returns-page";
import { CreateTicketPage } from "@/features/support/pages/create-ticket-page";
import { SupportPage } from "@/features/support/pages/support-page";
import { TicketDetailPage } from "@/features/support/pages/ticket-detail-page";
import { WishlistPage } from "@/features/wishlist/pages/wishlist-page";

export const appRoutes: RouteObject[] = [
  {
    element: <AppShell />,
    children: [
      { path: "/", element: <HomePage /> },
      { path: "/home", element: <HomePage /> },
      { path: "/products", element: <ProductListPage /> },
      { path: "/products/:productId", element: <ProductDetailPage /> },
      { path: "/cart", element: <CartPage /> },
      { path: "/forgot-password", element: <ForgotPasswordPage /> },
      { path: "/reset-password", element: <ResetPasswordPage /> },
      {
        element: <GuestOnlyRoute />,
        children: [
          { path: "/login", element: <LoginPage /> },
          { path: "/register", element: <RegisterPage /> },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [
          {
            element: <AccountLayout />,
            children: [
              { path: "/account", element: <AccountPage /> },
              { path: "/account/profile", element: <ProfilePage /> },
              { path: "/account/addresses", element: <AddressBookPage /> },
              { path: "/account/orders", element: <OrderHistoryPage /> },
              { path: "/account/orders/:orderId", element: <OrderDetailsPage /> },
              { path: "/account/orders/:orderId/tracking", element: <OrderTrackingPage /> },
              { path: "/account/orders/:orderId/return", element: <CreateReturnPage /> },
              { path: "/account/returns", element: <ReturnsPage /> },
              { path: "/account/returns/:returnId", element: <ReturnDetailsPage /> },
              { path: "/account/support", element: <SupportPage /> },
              { path: "/account/support/new", element: <CreateTicketPage /> },
              { path: "/account/support/:ticketId", element: <TicketDetailPage /> },
              { path: "/account/settings", element: <AccountSettingsPage /> },
            ],
          },
          { path: "/assistant", element: <AssistantPage /> },
          { path: "/wishlist", element: <WishlistPage /> },
          { path: "/checkout", element: <CheckoutPage /> },
          { path: "/orders/:orderId", element: <OrderConfirmationPage /> },
        ],
      },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
];

export const router = createBrowserRouter(appRoutes);
