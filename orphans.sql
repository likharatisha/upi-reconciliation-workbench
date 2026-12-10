-- Payment records with no valid order. This could be a missing order
-- export, an invalid order ID, or an order quarantined by validation.
SELECT p.payment_ref, p.order_id, p.amount_paise, p.gateway_status
FROM payments p LEFT JOIN orders o ON p.order_id = o.order_id
WHERE o.order_id IS NULL
ORDER BY p.payment_ref;
