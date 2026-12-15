-- Enable query statistics on the sample monitored database
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

-- Create a least-privilege monitoring role
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'querylens_monitor') THEN
        CREATE ROLE querylens_monitor WITH LOGIN PASSWORD 'querylens_monitor_dev';
    END IF;
END
$$;

GRANT pg_monitor TO querylens_monitor;
GRANT pg_read_all_stats TO querylens_monitor;

-- Sample e-commerce schema for observing real metrics and execution plans
CREATE TABLE IF NOT EXISTS customers (
    id BIGSERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    tier TEXT NOT NULL DEFAULT 'standard',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS order_items (
    id BIGSERIAL PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price_cents INTEGER NOT NULL
);

INSERT INTO customers (email, full_name, tier)
SELECT
    'customer_' || g || '@example.com',
    'Customer ' || g,
    CASE WHEN g % 10 = 0 THEN 'vip' ELSE 'standard' END
FROM generate_series(1, 5000) AS g
ON CONFLICT DO NOTHING;

INSERT INTO orders (customer_id, status, total_cents, created_at)
SELECT
    ((g - 1) % 5000) + 1,
    CASE WHEN g % 5 = 0 THEN 'pending' WHEN g % 3 = 0 THEN 'shipped' ELSE 'completed' END,
    ((g * 37) % 25000) + 500,
    NOW() - ((g % 90) || ' days')::INTERVAL
FROM generate_series(1, 25000) AS g;

GRANT SELECT ON ALL TABLES IN SCHEMA public TO querylens_monitor;
ANALYZE customers;
ANALYZE orders;
