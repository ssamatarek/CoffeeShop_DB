USE master;
GO

IF DB_ID('DB1') IS NULL
CREATE DATABASE DB1;
GO

USE DB1;
GO

SET XACT_ABORT ON;
BEGIN TRY
    BEGIN TRANSACTION;

    DECLARE @fresh bit = CASE WHEN OBJECT_ID('dbo.Customer', 'U') IS NULL THEN 1 ELSE 0 END;
    IF @fresh = 1
    BEGIN
        CREATE TABLE dbo.Customer (
            customer_id INT IDENTITY(1,1) PRIMARY KEY,
            full_name VARCHAR(100) NOT NULL,
            phone VARCHAR(20),
            address VARCHAR(200)
        );

        CREATE TABLE dbo.Category (
            category_id INT IDENTITY(1,1) PRIMARY KEY,
            category_name VARCHAR(100) NOT NULL
        );

        CREATE TABLE dbo.Product (
            product_id INT IDENTITY(1,1) PRIMARY KEY,
            product_name VARCHAR(100) NOT NULL,
            price DECIMAL(10,2) NOT NULL,
            stock INT NOT NULL,
            category_id INT NOT NULL,
            FOREIGN KEY (category_id) REFERENCES dbo.Category(category_id)
        );

        CREATE TABLE dbo.OrderTable (
            order_id INT IDENTITY(1,1) PRIMARY KEY,
            order_date DATETIME DEFAULT GETDATE(),
            status VARCHAR(30) DEFAULT 'Pending',
            customer_id INT NOT NULL,
            FOREIGN KEY (customer_id) REFERENCES dbo.Customer(customer_id)
        );

        CREATE TABLE dbo.OrderItem (
            order_id INT NOT NULL,
            product_id INT NOT NULL,
            quantity INT NOT NULL,
            PRIMARY KEY (order_id, product_id),
            FOREIGN KEY (order_id) REFERENCES dbo.OrderTable(order_id),
            FOREIGN KEY (product_id) REFERENCES dbo.Product(product_id)
        );

    END;

    -- The original schema had no historical sale price. Snapshot its last visible total.
    IF COL_LENGTH('dbo.OrderItem', 'unit_price') IS NULL
    BEGIN
        ALTER TABLE dbo.OrderItem ADD unit_price DECIMAL(10,2) NULL;
        EXEC(N'UPDATE i SET unit_price = p.price
               FROM dbo.OrderItem i JOIN dbo.Product p ON p.product_id = i.product_id;
               ALTER TABLE dbo.OrderItem ALTER COLUMN unit_price DECIMAL(10,2) NOT NULL;
               ALTER TABLE dbo.OrderItem ADD CONSTRAINT CK_OrderItem_price CHECK (unit_price >= 0);');

        -- Old cancellations retained their stock reservation. Release it once on upgrade.
        UPDATE p SET stock = p.stock + r.units
        FROM dbo.Product p JOIN (
            SELECT i.product_id, SUM(CAST(i.quantity AS bigint)) AS units
            FROM dbo.OrderItem i JOIN dbo.OrderTable o ON o.order_id = i.order_id
            WHERE o.status = 'Cancelled' GROUP BY i.product_id
        ) r ON r.product_id = p.product_id;

        ALTER TABLE dbo.Product ADD CONSTRAINT CK_Product_price CHECK (price >= 0),
            CONSTRAINT CK_Product_stock CHECK (stock >= 0);
        ALTER TABLE dbo.OrderItem ADD CONSTRAINT CK_OrderItem_quantity CHECK (quantity > 0);
        ALTER TABLE dbo.OrderTable ALTER COLUMN order_date DATETIME NOT NULL;
        ALTER TABLE dbo.OrderTable ALTER COLUMN status VARCHAR(30) NOT NULL;
        ALTER TABLE dbo.OrderTable ADD CONSTRAINT CK_Order_status
            CHECK (status COLLATE Latin1_General_100_BIN2 IN ('Pending','Preparing','Completed','Cancelled'));
    END;

    EXEC(N'CREATE OR ALTER VIEW dbo.order_totals AS
           SELECT o.order_id, o.customer_id, o.order_date, o.status,
                  COALESCE(SUM(i.unit_price * i.quantity), 0) AS total
           FROM dbo.OrderTable o LEFT JOIN dbo.OrderItem i ON i.order_id = o.order_id
           GROUP BY o.order_id, o.customer_id, o.order_date, o.status;');

    IF @fresh = 1
    BEGIN
        INSERT INTO dbo.Category (category_name)
        VALUES
        ('Coffee'),
        ('Tea'),
        ('Juice'),
        ('Desserts');

        INSERT INTO dbo.Customer (full_name, phone, address)
        VALUES
        ('Ahmed Mohamed', '01012345678', 'Cairo'),
        ('Sara Ali', '01112345678', 'Giza');

        INSERT INTO dbo.Product (product_name, price, stock, category_id)
        VALUES
        ('Espresso', 50, 30, 1),
        ('Cappuccino', 70, 25, 1),
        ('Green Tea', 35, 20, 2),
        ('Orange Juice', 45, 15, 3),
        ('Chocolate Cake', 80, 10, 4);

        INSERT INTO dbo.OrderTable (customer_id,status) VALUES (1,'Completed'),(2,'Pending');
        EXEC(N'INSERT INTO dbo.OrderItem (order_id,product_id,quantity,unit_price)
               SELECT d.order_id, p.product_id, d.quantity, p.price
               FROM (VALUES (1,1,2),(1,3,1),(2,2,1)) d(order_id,product_id,quantity)
               JOIN dbo.Product p ON p.product_id = d.product_id;');
        UPDATE p SET stock = stock - d.units FROM dbo.Product p JOIN (
            SELECT product_id, SUM(quantity) AS units FROM dbo.OrderItem GROUP BY product_id
        ) d ON d.product_id = p.product_id;
    END;
    COMMIT;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0 ROLLBACK;
    THROW;
END CATCH;
GO
SELECT * FROM dbo.order_totals ORDER BY order_id;
