# Fulfilment and operations (0.4.0)

## Shipments and carrier updates

A shipment is attached to a paid order and records a carrier, tracking number,
optional tracking URL, service, and estimated delivery date. Staff can record
tracking events manually from the order detail page. Carrier integrations
should translate their provider payloads into the normalized event format
accepted by `POST /catalog/shipping/webhooks/events/`.

The webhook requires an HMAC-SHA256 signature of the exact UTF-8 request body
in `X-AxiomLite-Signature` (hex digest, optionally prefixed with `sha256=`).
Configure a long random `CATALOG_SHIPPING_WEBHOOK_SECRET`. The JSON object must
contain `event_id`, `tracking_number`, `status`, and an ISO-8601 `occurred_at`.
`carrier`, `description`, and `location` are optional. Supported status values
are `LABEL_CREATED`, `PICKED_UP`, `IN_TRANSIT`, `OUT_FOR_DELIVERY`,
`DELIVERED`, `EXCEPTION`, `RETURNED`, and `CANCELLED`.

`event_id` is the provider's stable event identifier and deduplicates webhook
retries. Old/out-of-order events remain in the timeline but cannot roll the
current shipment status backwards. Carrier-specific shipment creation, label
purchase, and rate calculation are intentionally adapter-specific: no carrier
was selected as a project-wide dependency in this release.

## ZarinPal refunds

Refund requests use ZarinPal's v4 GraphQL Refunds API. Configure
`ZARINPAL_ACCESS_TOKEN` (the access token is separate from the merchant ID),
and keep it outside source control. `ZARINPAL_GRAPHQL_URL` and
`ZARINPAL_GRAPHQL_TIMEOUT` can be overridden for a controlled environment.

The REST payment callback used by this project returns an authority and
transaction reference, whereas the GraphQL refund mutation requires the
provider's transaction `session_id`. The `Payment.session_id` field is
intentionally editable by authorized finance staff in the Payment admin. Add
the session ID from the ZarinPal transaction details before requesting a
refund. Refunds are currently enabled for successful ZarinPal payments in IRR
or IRT; other payment methods require their own provider-specific adapter.

Every local request gets a unique idempotency key and an immutable audit row.
A request in `PROCESSING` or `UNKNOWN` blocks another refund for that payment.
A network timeout or malformed response is treated as an unknown outcome, not
as a failure, because the provider may have processed it. Use **Reconcile
status** or verify the reference in the ZarinPal merchant portal before doing
anything else. The application never automatically resubmits an ambiguous
refund request. If the provider did not return a reference, look up the refund
in the merchant portal, enter its refund ID in the operations panel, and
reconcile it against the API. Partial refunds are tracked in the separate
`Order.refund_status` field; the order's shipping/lifecycle status remains
intact until all successful payment amounts have been refunded.

## Invoices

A paid order gets one invoice snapshot automatically after payment commits.
Staff can generate a missing invoice from the order operations page. The
invoice snapshots customer details, addresses, line items, discount, tax, and
total; it does not change when catalog prices change. The HTML invoice has a
Print / Save as PDF action and is available to the owning customer and staff
with invoice-view permission.

Tax is derived from the successful payment amount minus the order's post-
discount total, matching the existing checkout VAT calculation. Shipping
charges are not separately itemized because the current checkout model does
not yet collect them.

## Order operations

The staff order detail page consolidates shipments, tracking events, refund
history/reconciliation, invoice generation, and private internal notes. Notes
are staff-only and are not included in the customer order page or invoice.
Order status continues to be changed through guarded service transitions;
payment success and refund success are only recorded after gateway
verification/provider confirmation.

## Deployment checklist

- Set `ZARINPAL_ACCESS_TOKEN` only in the server environment/secret manager.
- Set a high-entropy `CATALOG_SHIPPING_WEBHOOK_SECRET` and require HTTPS.
- Grant staff the relevant `catalog.add_shipment`,
  `catalog.add_shipmentevent`, `catalog.add_refund`, `catalog.change_refund`,
  `catalog.add_invoice`, `catalog.view_invoice`, `catalog.add_ordernote`, and
  `catalog.view_ordernote` permissions as appropriate.
- Run migrations and the catalog fulfilment/payment tests before deployment.
- Test refund requests and reconciliation in the ZarinPal sandbox/merchant
  environment before enabling them for live payments.
