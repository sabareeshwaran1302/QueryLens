-- Generates realistic read and aggregate workload against the sample database
-- so pg_stat_statements captures varied query patterns.

SELECT count(*) FROM orders WHERE customer_id = 105;
SELECT status, count(*), avg(total_cents) FROM orders GROUP BY status;
SELECT c.id, c.email, count(o.id) AS order_count
FROM customers c
LEFT JOIN orders o ON o.customer_id = c.id
WHERE c.tier = 'vip'
GROUP BY c.id, c.email
ORDER BY order_count DESC
LIMIT 25;
SELECT * FROM orders WHERE total_cents > 20000 ORDER BY created_at DESC LIMIT 50;
