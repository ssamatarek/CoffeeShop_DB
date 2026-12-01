# Coffee Shop Management System

A local Python/Tkinter application for customers, categories, products and orders backed by Microsoft SQL Server.

## Run on Windows

1. Install Python 3 with Tkinter, SQL Server 2016 SP1 or newer, SQL Server Management Studio and Microsoft ODBC Driver 17 for SQL Server.
2. In SSMS, connect to your instance and execute all of `SQLQuery3.sql` as a login with database creation or migration permissions. It creates or upgrades `DB1`. Run setup once at a time with the application closed.
3. From the project folder run `python -m pip install -r requirements.txt`.
4. Run `python cafe_app.py`. By default it connects to localhost/DB1 with Windows authentication. To use SQL Express, set the following in PowerShell before starting Python:

```powershell
$env:COFFEE_DB_CONNECTION = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=.\SQLEXPRESS;DATABASE=DB1;Trusted_Connection=yes;TrustServerCertificate=yes;'
```

If you have ODBC Driver 18, substitute its installed driver name. The same Python interpreter should install dependencies and run the app.

## Existing installations

Back up DB1 before upgrading. Existing lines are valued at their last visible catalog price because the original schema never recorded a sale price. Future sales store the agreed price at checkout. The migration assumes the original cancellation behavior and returns the reserved quantities on legacy cancelled orders once. If inventory was corrected manually, reconcile those quantities before applying the upgrade. Invalid legacy prices, quantities, stock, dates or statuses must be corrected before migration; a failed upgrade rolls back. Rerunning a successful setup preserves data and never re-seeds demo orders.

## Fresh demo and checks

A new database includes two customers, four categories, five products and two orders. The completed order totals EGP 135 (two Espressos and one Green Tea). The pending order totals EGP 70 (one Cappuccino).

- Change the Espresso price. The completed order's total and line prices stay fixed.
- Cancel the pending Cappuccino order. Stock goes from 24 to 25. Repeating cancellation or deleting that cancelled order leaves stock at 25.
- A Pending order can enter Preparing, Completed or Cancelled. Preparing can enter Completed or Cancelled. Completed sales are retained. Cancelled orders can be deleted. Deleting an active order releases its reserved stock.
- Add two products with insufficient stock for the second and save. The complete sale rolls back, including the first stock deduction.
- Run the setup script again. Existing orders, inventory and totals are preserved.

[Conceptual ERD](erd.png) · [Physical schema](relational_schema.png)

## Regression tests

Use a separate test instance of DB1 initialized with the same SQL script. Set
`COFFEE_TEST_CONNECTION` to its ODBC connection string and run
`python -m unittest -v test_orders`. Each test creates and removes its own records.
