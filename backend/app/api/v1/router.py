"""Root router for API v1 endpoints."""

from fastapi import APIRouter

from app.ai.approvals.router import approvals_router
from app.ai.memory.router import memory_router
from app.ai.rag.router import admin_rag_router, knowledge_search_router
from app.ai.router import admin_ai_router
from app.api.v1.health import router as health_router
from app.modules.addresses.router import router as addresses_router
from app.modules.ai.router import router as ai_router
from app.modules.auth.router import router as auth_router
from app.modules.cart.router import router as cart_router
from app.modules.categories.router import router as categories_router
from app.modules.customers.router import (
    admin_customers_router,
    admin_users_router,
)
from app.modules.inventory.router import router as inventory_router
from app.modules.orders.router import admin_router as admin_orders_router
from app.modules.orders.router import router as orders_router
from app.modules.payments.router import admin_router as admin_payments_router
from app.modules.payments.router import router as payments_router
from app.modules.products.router import router as products_router
from app.modules.refunds.router import admin_router as admin_refunds_router
from app.modules.refunds.router import router as refunds_router
from app.modules.returns.router import admin_router as admin_returns_router
from app.modules.returns.router import router as returns_router
from app.modules.reviews.router import admin_router as admin_reviews_router
from app.modules.reviews.router import product_reviews_router
from app.modules.reviews.router import router as reviews_router
from app.modules.shipping.router import admin_router as admin_shipments_router
from app.modules.shipping.router import router as shipments_router
from app.modules.shipping.router import webhook_router as shipping_webhooks_router
from app.modules.support.router import admin_router as admin_support_router
from app.modules.support.router import router as support_router
from app.modules.wishlist.router import router as wishlist_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(admin_ai_router)
api_v1_router.include_router(admin_rag_router)
api_v1_router.include_router(knowledge_search_router)
api_v1_router.include_router(approvals_router)
api_v1_router.include_router(memory_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(admin_customers_router)
api_v1_router.include_router(admin_users_router)
api_v1_router.include_router(addresses_router)
api_v1_router.include_router(categories_router)
api_v1_router.include_router(products_router)
api_v1_router.include_router(inventory_router)
api_v1_router.include_router(cart_router)
api_v1_router.include_router(wishlist_router)
api_v1_router.include_router(orders_router)
api_v1_router.include_router(admin_orders_router)
api_v1_router.include_router(payments_router)
api_v1_router.include_router(admin_payments_router)
api_v1_router.include_router(shipments_router)
api_v1_router.include_router(shipping_webhooks_router)
api_v1_router.include_router(admin_shipments_router)
api_v1_router.include_router(returns_router)
api_v1_router.include_router(admin_returns_router)
api_v1_router.include_router(refunds_router)
api_v1_router.include_router(admin_refunds_router)
api_v1_router.include_router(product_reviews_router)
api_v1_router.include_router(reviews_router)
api_v1_router.include_router(admin_reviews_router)
api_v1_router.include_router(support_router)
api_v1_router.include_router(admin_support_router)
