USE master;
GO

IF DB_ID('DB1') IS NULL
CREATE DATABASE DB1;
GO

USE DB1;
GO

CREATE TABLE Customer (
    customer_id INT IDENTITY(1,1) PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    address VARCHAR(200)
);
GO

CREATE TABLE Category (
    category_id INT IDENTITY(1,1) PRIMARY KEY,
    category_name VARCHAR(100) NOT NULL
);
GO

CREATE TABLE Product (
    product_id INT IDENTITY(1,1) PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    price DECIMAL(10,2) NOT NULL,
    stock INT NOT NULL,
    category_id INT NOT NULL,
    FOREIGN KEY (category_id) REFERENCES Category(category_id)
);
GO

CREATE TABLE OrderTable (
    order_id INT IDENTITY(1,1) PRIMARY KEY,
    order_date DATETIME DEFAULT GETDATE(),
    status VARCHAR(30) DEFAULT 'Pending',
    customer_id INT NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES Customer(customer_id)
);
GO

CREATE TABLE OrderItem (
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL,
    PRIMARY KEY (order_id, product_id),
    FOREIGN KEY (order_id) REFERENCES OrderTable(order_id),
    FOREIGN KEY (product_id) REFERENCES Product(product_id)
);
GO

CREATE VIEW order_totals AS
SELECT
    O.order_id,
    O.customer_id,
    O.order_date,
    O.status,
    COALESCE(SUM(P.price * OI.quantity), 0) AS total
FROM OrderTable O
LEFT JOIN OrderItem OI ON O.order_id = OI.order_id
LEFT JOIN Product P ON OI.product_id = P.product_id
GROUP BY
    O.order_id,
    O.customer_id,
    O.order_date,
    O.status;
GO

INSERT INTO Category (category_name)
VALUES
('Coffee'),
('Tea'),
('Juice'),
('Desserts');
GO

INSERT INTO Customer (full_name, phone, address)
VALUES
('Ahmed Mohamed', '01012345678', 'Cairo'),
('Sara Ali', '01112345678', 'Giza');
GO

INSERT INTO Product (product_name, price, stock, category_id)
VALUES
('Espresso', 50, 30, 1),
('Cappuccino', 70, 25, 1),
('Green Tea', 35, 20, 2),
('Orange Juice', 45, 15, 3),
('Chocolate Cake', 80, 10, 4);
GO

SELECT * FROM Customer;
SELECT * FROM Category;
SELECT * FROM Product;
SELECT * FROM OrderTable;
SELECT * FROM OrderItem;
SELECT * FROM order_totals;
GO