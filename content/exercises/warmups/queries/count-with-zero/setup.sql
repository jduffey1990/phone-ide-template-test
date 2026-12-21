CREATE TABLE customers (
  id INTEGER PRIMARY KEY,
  name TEXT NOT NULL
);

CREATE TABLE orders (
  id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(id),
  total_cents INTEGER NOT NULL
);

INSERT INTO customers (id, name) VALUES
  (1, 'Ada'),
  (2, 'Grace'),
  (3, 'Linus'),
  (4, 'Dana');

INSERT INTO orders (id, customer_id, total_cents) VALUES
  (1, 1, 1200),
  (2, 1, 450),
  (3, 2, 3000),
  (4, 3, 999),
  (5, 3, 120),
  (6, 3, 75);
