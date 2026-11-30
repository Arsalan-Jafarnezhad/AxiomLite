# Catalog Improvement Priority Plan

## Already applied
- Session cart service and endpoints
- Transactional checkout with pricing service
- ZarinPal request/verify adapter and payment-attempt model
- Stock reservations and commit/release
- Coupon validation in checkout
- Order status transition helpers
- Celery task structure (notifications, etc.)
- Payment callback security/idempotency foundations

## Priority 1 (correctness/reliability)
1. Payment reconciliation + unknown outcome handling
2. Expired pending order/reservation cleanup tasks wired to beat
3. Duplicate callback concurrency tests
4. Coupon reservation/redemption counter concurrency hardening
5. Order transition service centralization and invalid transition guards

## Priority 2 (customer experience)
6. Customer order history/detail views with ownership checks
7. Payment result pages (success/failure/cancelled/pending)
8. Storefront homepage/product listing/detail
9. Cart UI with quantity controls and coupon
10. Checkout form UX/loading states

## Priority 3 (commerce features)
11. Wishlist/favorites
12. Product reviews/ratings moderation
13. Saved addresses + profiles
14. Shipping carrier/tracking + delivery confirmation
15. Inventory back-in-stock alerts

## Priority 4 (operations/analytics)
16. Invoices/PDF generation
17. Refund workflow with gateway support
18. Sales analytics dashboards
19. Bulk import/export tools
20. Audit logging and admin reports

## Notes
- Keep using existing models/services; avoid parallel implementations.
- Validate each phase with targeted tests before next.
