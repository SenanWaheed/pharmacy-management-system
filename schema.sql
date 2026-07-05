-- ==========================================================
-- WAHEED MEDICAL STORE DATABASE
-- MySQL 8.0
-- ==========================================================
DROP DATABASE IF EXISTS waheed_medical_store;
CREATE DATABASE waheed_medical_store
CHARACTER SET utf8mb4
COLLATE utf8mb4_unicode_ci;
USE waheed_medical_store;

-- ==========================================================
-- SUPPLIER
-- ==========================================================
CREATE TABLE supplier (
    supplier_id INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    phone       VARCHAR(15)  NOT NULL UNIQUE,
    address     VARCHAR(255) NOT NULL
);

-- ==========================================================
-- MEDICINE
-- ==========================================================
CREATE TABLE medicine (
    medicine_id INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(150)  NOT NULL,
    price       DECIMAL(10,2) NOT NULL,
    quantity    INT           NOT NULL DEFAULT 0,
    expiry_date DATE          NOT NULL,
    supplier_id INT           NOT NULL,
    CONSTRAINT fk_supplier FOREIGN KEY (supplier_id)
        REFERENCES supplier(supplier_id)
        ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT chk_price    CHECK (price > 0),
    CONSTRAINT chk_quantity CHECK (quantity >= 0)
);

-- ==========================================================
-- CUSTOMER
-- ==========================================================
CREATE TABLE customer (
    customer_id INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    phone       VARCHAR(15)  UNIQUE NOT NULL
);

-- ==========================================================
-- SALE
-- ==========================================================
CREATE TABLE sale (
    sale_id      INT           AUTO_INCREMENT PRIMARY KEY,
    sale_date    DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
    customer_id  INT           NOT NULL,
    CONSTRAINT fk_customer FOREIGN KEY (customer_id)
        REFERENCES customer(customer_id)
        ON UPDATE CASCADE ON DELETE RESTRICT
);

-- ==========================================================
-- SALE DETAILS
-- ==========================================================
CREATE TABLE sale_details (
    sale_detail_id INT           AUTO_INCREMENT PRIMARY KEY,
    sale_id        INT           NOT NULL,
    medicine_id    INT           NOT NULL,
    quantity       INT           NOT NULL,
    unit_price     DECIMAL(10,2) NOT NULL,
    CONSTRAINT fk_sale    FOREIGN KEY (sale_id)
        REFERENCES sale(sale_id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_medicine FOREIGN KEY (medicine_id)
        REFERENCES medicine(medicine_id)
        ON DELETE RESTRICT ON UPDATE CASCADE
);

-- ==========================================================
-- INDEXES
-- ==========================================================
CREATE INDEX idx_medicine_name ON medicine(name);
CREATE INDEX idx_customer_name ON customer(name);
CREATE INDEX idx_supplier_name ON supplier(name);
CREATE INDEX idx_sale_date     ON sale(sale_date);
CREATE INDEX idx_expiry        ON medicine(expiry_date);

-- ==========================================================
-- VIEW
-- ==========================================================
CREATE OR REPLACE VIEW medicine_search_view AS
SELECT
    m.medicine_id,
    m.name         AS medicine_name,
    m.price,
    m.quantity,
    m.expiry_date,
    s.name         AS supplier_name,
    CASE
        WHEN m.quantity   = 0          THEN 'OUT OF STOCK'
        WHEN m.expiry_date < CURDATE() THEN 'EXPIRED'
        ELSE 'AVAILABLE'
    END AS status
FROM medicine m
JOIN supplier s ON m.supplier_id = s.supplier_id;

-- ==========================================================
-- TRIGGER
-- Automatically reduce stock after every sale detail insert
-- ==========================================================
DELIMITER $$
CREATE TRIGGER trg_reduce_stock
AFTER INSERT ON sale_details
FOR EACH ROW
BEGIN
    UPDATE medicine
    SET quantity = quantity - NEW.quantity
    WHERE medicine_id = NEW.medicine_id;
END$$
DELIMITER ;