-- ============================================
-- Full Database Script: DDL + Sample Data
-- Based on provided ER Diagram (dbdiagram.io)
-- Brazilian E-Commerce Dataset (Olist)
-- ============================================
-- NOTE: 'product_name_lenght' and 'product_description_lenght'
-- are intentional typos preserved from the original Olist CSV
-- column names to ensure COPY statements work correctly.
-- ============================================


-- ============================================
-- TASK 1: DDL (Table Definitions)
-- ============================================

-- 1. GEOLOCATION
CREATE TABLE geolocation (
    zip_code_prefix     VARCHAR(10)     NOT NULL,
    geolocation_lat     FLOAT,
    geolocation_lng     FLOAT,
    geolocation_city    VARCHAR(100),
    geolocation_state   VARCHAR(50),
    PRIMARY KEY (zip_code_prefix)
);

-- 2. PRODUCT CATEGORY TRANSLATION
CREATE TABLE product_category_translation (
    product_category_name           VARCHAR(100)    NOT NULL,
    product_category_name_english   VARCHAR(100),
    PRIMARY KEY (product_category_name)
);

-- 3. CUSTOMERS
CREATE TABLE customers (
    customer_id                 VARCHAR(50)     NOT NULL,
    customer_unique_id          VARCHAR(50),
    customer_zip_code_prefix    VARCHAR(10),
    customer_city               VARCHAR(100),
    customer_state              VARCHAR(50),
    PRIMARY KEY (customer_id),
    FOREIGN KEY (customer_zip_code_prefix)
        REFERENCES geolocation(zip_code_prefix)
        ON DELETE SET NULL ON UPDATE CASCADE
);

-- 4. PRODUCTS
CREATE TABLE products (
    product_id                  VARCHAR(50)     NOT NULL,
    product_category_name       VARCHAR(100),
    product_name_lenght         INT,            -- typo preserved from source CSV
    product_description_lenght  INT,            -- typo preserved from source CSV
    product_photos_qty          INT,
    product_weight_g            INT,
    product_length_cm           INT,
    product_height_cm           INT,
    product_width_cm            INT,
    PRIMARY KEY (product_id),
    FOREIGN KEY (product_category_name)
        REFERENCES product_category_translation(product_category_name)
        ON DELETE SET NULL
);

-- 5. SELLERS
CREATE TABLE sellers (
    seller_id               VARCHAR(50)     NOT NULL,
    seller_zip_code_prefix  VARCHAR(10),
    seller_city             VARCHAR(100),
    seller_state            VARCHAR(50),
    PRIMARY KEY (seller_id),
    FOREIGN KEY (seller_zip_code_prefix)
        REFERENCES geolocation(zip_code_prefix)
        ON DELETE SET NULL ON UPDATE CASCADE
);

-- 6. ORDERS
CREATE TABLE orders (
    order_id                        VARCHAR(50)     NOT NULL,
    customer_id                     VARCHAR(50)     NOT NULL,
    order_status                    VARCHAR(50),
    order_purchase_timestamp        TIMESTAMP,
    order_approved_at               TIMESTAMP,
    order_delivered_carrier_date    TIMESTAMP,
    order_delivered_customer_date   TIMESTAMP,
    order_estimated_delivery_date   TIMESTAMP,
    PRIMARY KEY (order_id),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

-- 7. ORDER ITEMS
CREATE TABLE order_items (
    order_id            VARCHAR(50)     NOT NULL,
    order_item_id       INT             NOT NULL,
    product_id          VARCHAR(50)     NOT NULL,
    seller_id           VARCHAR(50)     NOT NULL,
    shipping_limit_date TIMESTAMP,
    price               FLOAT           CHECK (price >= 0),
    freight_value       FLOAT           CHECK (freight_value >= 0),
    PRIMARY KEY (order_id, order_item_id),
    FOREIGN KEY (order_id)   REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id),
    FOREIGN KEY (seller_id)  REFERENCES sellers(seller_id)
);

-- 8. ORDER PAYMENTS
CREATE TABLE order_payments (
    order_id                VARCHAR(50)     NOT NULL,
    payment_sequential      INT             NOT NULL,
    payment_type            VARCHAR(50),
    payment_installments    INT,
    payment_value           FLOAT           CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);

-- 9. ORDER REVIEWS
CREATE TABLE order_reviews (
    review_id               VARCHAR(50)     NOT NULL,
    order_id                VARCHAR(50)     NOT NULL,
    review_score            INT             CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    VARCHAR(255),
    review_comment_message  VARCHAR(1000),
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    PRIMARY KEY (review_id),
    FOREIGN KEY (order_id) REFERENCES orders(order_id)
);


-- ============================================
-- TASK 2: Sample Data (INSERT Statements)
-- ============================================

-- GEOLOCATION (must be inserted first — referenced by customers and sellers)
-- Added Houston (77001) to match all customer zip codes
INSERT INTO geolocation VALUES
('10001', 40.7128, -74.0060, 'new_york',     'NY'),
('90001', 34.0522, -118.2437, 'los_angeles', 'CA'),
('60601', 41.8781, -87.6298,  'chicago',     'IL'),
('77001', 29.7604, -95.3698,  'houston',     'TX'),
('94105', 37.7749, -122.4194, 'san_francisco','CA'),
('73301', 30.2672, -97.7431,  'austin',      'TX');

-- PRODUCT CATEGORY TRANSLATION
-- First column is the category key, second is the English label
INSERT INTO product_category_translation VALUES
('electronics',  'electronics'),
('furniture',    'furniture'),
('toys',         'toys'),
('books',        'books');

-- CUSTOMERS
INSERT INTO customers VALUES
('c1', 'u1', '10001', 'new_york',     'NY'),
('c2', 'u2', '90001', 'los_angeles',  'CA'),
('c3', 'u3', '60601', 'chicago',      'IL'),
('c4', 'u4', '77001', 'houston',      'TX');

-- PRODUCTS
INSERT INTO products VALUES
('p1', 'electronics', 12, 120, 3, 800,   25,  10, 8),
('p2', 'furniture',   20, 250, 5, 20000, 120, 60, 50),
('p3', 'toys',        8,  80,  2, 300,   15,  8,  5),
('p4', 'books',       15, 200, 1, 500,   20,  3,  15);

-- SELLERS
INSERT INTO sellers VALUES
('s1', '94105', 'san_francisco', 'CA'),
('s2', '10001', 'new_york',      'NY'),
('s3', '73301', 'austin',        'TX');

-- ORDERS
INSERT INTO orders VALUES
('o1', 'c1', 'delivered',  '2023-01-10 09:15:00', '2023-01-10 10:00:00', '2023-01-11 08:00:00', '2023-01-14 14:30:00', '2023-01-16 00:00:00'),
('o2', 'c2', 'shipped',    '2023-02-05 13:20:00', '2023-02-05 14:00:00', '2023-02-06 09:30:00', NULL,                  '2023-02-12 00:00:00'),
('o3', 'c3', 'processing', '2023-03-01 08:45:00', NULL,                  NULL,                  NULL,                  '2023-03-10 00:00:00'),
('o4', 'c4', 'delivered',  '2023-03-15 16:10:00', '2023-03-15 17:00:00', '2023-03-16 10:00:00', '2023-03-18 18:20:00', '2023-03-20 00:00:00');

-- ORDER ITEMS
INSERT INTO order_items VALUES
('o1', 1, 'p1', 's1', '2023-01-11 00:00:00', 199.99, 15.00),
('o1', 2, 'p3', 's2', '2023-01-11 00:00:00', 25.50,  5.00),
('o2', 1, 'p2', 's3', '2023-02-06 00:00:00', 450.00, 40.00),
('o3', 1, 'p4', 's2', '2023-03-02 00:00:00', 18.75,  3.50),
('o3', 2, 'p1', 's1', '2023-03-02 00:00:00', 210.00, 12.00),
('o4', 1, 'p2', 's3', '2023-03-16 00:00:00', 500.00, 45.00);

-- ORDER PAYMENTS
INSERT INTO order_payments VALUES
('o1', 1, 'credit_card', 2, 215.00),
('o2', 1, 'debit_card',  1, 490.00),
('o3', 1, 'voucher',     1, 240.00),
('o4', 1, 'credit_card', 3, 545.00);

-- ORDER REVIEWS
INSERT INTO order_reviews VALUES
('r1', 'o1', 5, 'Great!',     'Fast delivery and good quality', '2023-01-15 00:00:00', '2023-01-16 00:00:00'),
('r2', 'o2', 4, 'Good',       'Product as expected',           '2023-02-10 00:00:00', '2023-02-11 00:00:00'),
('r3', 'o3', 3, NULL,          NULL,                           '2023-03-05 00:00:00', NULL),
('r4', 'o4', 5, 'Excellent',  'Very satisfied',                '2023-03-19 00:00:00', '2023-03-20 00:00:00');