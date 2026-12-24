CREATE TABLE IF NOT EXISTS products (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    price_cents INTEGER NOT NULL CHECK (price_cents > 0)
);

CREATE TABLE IF NOT EXISTS inventory (
    product_id INTEGER PRIMARY KEY REFERENCES products(id),
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE IF NOT EXISTS orders (
    id BIGSERIAL PRIMARY KEY,
    product_id INTEGER NOT NULL REFERENCES products(id),
    product_name TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_cents INTEGER NOT NULL CHECK (total_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO products (id, name, description, price_cents) VALUES
    (1, 'Desk Lamp', 'A compact lamp for late-night study sessions.', 2499),
    (2, 'Notebook Set', 'Three durable notebooks for class and project notes.', 1299),
    (3, 'Travel Mug', 'An insulated mug for coffee on the go.', 1899)
ON CONFLICT (id) DO NOTHING;

INSERT INTO inventory (product_id, available) VALUES (1, 5000), (2, 5000), (3, 5000)
ON CONFLICT (product_id) DO NOTHING;

SELECT setval(pg_get_serial_sequence('products', 'id'), (SELECT MAX(id) FROM products));
