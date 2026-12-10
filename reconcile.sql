-- Left join keeps orders with no payment rows. An unsuccessful retry
-- does not prevent an order from matching one valid successful payment.
WITH payment_totals AS (
    SELECT order_id,
           COUNT(*) AS payment_attempts,
           SUM(CASE WHEN gateway_status = 'SUCCESS' THEN 1 ELSE 0 END) AS successful_attempts,
           SUM(CASE WHEN gateway_status = 'SUCCESS' THEN amount_paise ELSE 0 END) AS paid_paise,
           MAX(CASE WHEN gateway_status = 'PENDING' THEN 1 ELSE 0 END) AS has_pending
    FROM payments
    GROUP BY order_id
),
quality AS (
    SELECT DISTINCT record_id AS order_id FROM rejected
    WHERE source = 'orders' AND reason <> 'EXACT_DUPLICATE'
    UNION
    SELECT DISTINCT order_id FROM rejected
    WHERE source = 'payments' AND reason <> 'EXACT_DUPLICATE'
)
SELECT o.order_id, o.order_date, o.amount_paise AS expected_paise,
       COALESCE(p.paid_paise, 0) AS paid_paise,
       COALESCE(p.paid_paise, 0) - o.amount_paise AS difference_paise,
       COALESCE(p.payment_attempts, 0) AS payment_attempts,
       COALESCE(p.successful_attempts, 0) AS successful_attempts,
       CASE
           WHEN q.order_id IS NOT NULL THEN 'DATA_QUALITY_REVIEW'
           WHEN p.order_id IS NULL THEN 'MISSING_PAYMENT'
           WHEN p.successful_attempts > 1 THEN 'MULTIPLE_SUCCESSFUL_PAYMENTS'
           WHEN p.successful_attempts = 1 AND p.paid_paise <> o.amount_paise THEN 'AMOUNT_MISMATCH'
           WHEN p.successful_attempts = 1 THEN 'MATCHED'
           WHEN p.has_pending = 1 THEN 'PENDING'
           ELSE 'FAILED_ONLY'
       END AS status
FROM orders o
LEFT JOIN payment_totals p ON p.order_id = o.order_id
LEFT JOIN quality q ON q.order_id = o.order_id
ORDER BY o.order_id;
