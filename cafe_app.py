
import tkinter as tk
from tkinter import ttk, messagebox
from decimal import Decimal, InvalidOperation
import pyodbc

# ---------------------------------------------------------------- settings
CONN_STR = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=localhost;"          # e.g. localhost\\SQLEXPRESS
    "DATABASE=DB1;"
    "Trusted_Connection=yes;"    # Windows auth. For SQL auth use UID=...;PWD=...;
    "TrustServerCertificate=yes;"
)
ORDER_STATUSES = ["Pending", "Preparing", "Completed", "Cancelled"]


# ---------------------------------------------------------------- db helpers
def get_conn():
    return pyodbc.connect(CONN_STR)


def query(sql, params=()):
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=()):
    conn = get_conn()
    try:
        conn.cursor().execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def show_error(e):
    messagebox.showerror("Error", str(e))


# ---------------------------------------------------------------- generic CRUD tab
class CrudTab(ttk.Frame):
    """fields: (column, label, kind, required)  kind: text | int | decimal | combo"""

    def __init__(self, parent, table, pk, fields, combo_sql=None):
        super().__init__(parent, padding=10)
        self.table, self.pk, self.fields, self.combo_sql = table, pk, fields, combo_sql
        self.widgets = {}
        self.selected_id = None

        form = ttk.LabelFrame(self, text="Data", padding=10)
        form.pack(fill="x")
        for i, (col, label, kind, _) in enumerate(fields):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=3)
            if kind == "combo":
                w = ttk.Combobox(form, state="readonly", width=37)
            else:
                w = ttk.Entry(form, width=40)
            w.grid(row=i, column=1, padx=8, pady=3)
            self.widgets[col] = w

        btns = ttk.Frame(self)
        btns.pack(fill="x", pady=8)
        for text, cmd in [("Add", self.add), ("Update", self.update),
                          ("Delete", self.delete), ("Clear", self.clear)]:
            ttk.Button(btns, text=text, command=cmd).pack(side="left", padx=4)

        cols = [pk] + [f[0] for f in fields]
        self.tree = ttk.Treeview(self, columns=cols, show="headings", height=12)
        for c in cols:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=120)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.refresh()

    # -- data
    def refresh(self):
        try:
            if self.combo_sql:
                items = [f"{r[0]} - {r[1]}" for r in query(self.combo_sql)]
                for col, _, kind, _ in self.fields:
                    if kind == "combo":
                        self.widgets[col]["values"] = items
            cols = ", ".join([self.pk] + [f[0] for f in self.fields])
            rows = query(f"SELECT {cols} FROM {self.table} ORDER BY {self.pk}")
            self.tree.delete(*self.tree.get_children())
            for r in rows:
                self.tree.insert("", "end", values=[("" if v is None else v) for v in r])
        except Exception as e:
            show_error(e)

    def get_values(self):
        vals = []
        for col, label, kind, required in self.fields:
            raw = self.widgets[col].get().strip()
            if not raw:
                if required:
                    raise ValueError(f"'{label}' is required")
                vals.append(None)
                continue
            try:
                if kind == "int":
                    vals.append(int(raw))
                elif kind == "decimal":
                    vals.append(Decimal(raw))
                elif kind == "combo":
                    vals.append(int(raw.split(" - ")[0]))
                else:
                    vals.append(raw)
            except (ValueError, InvalidOperation):
                raise ValueError(f"'{label}' has an invalid value")
        return vals

    # -- actions
    def add(self):
        try:
            vals = self.get_values()
            cols = ", ".join(f[0] for f in self.fields)
            marks = ", ".join("?" for _ in self.fields)
            execute(f"INSERT INTO {self.table} ({cols}) VALUES ({marks})", vals)
            self.clear()
            self.refresh()
        except Exception as e:
            show_error(e)

    def update(self):
        if self.selected_id is None:
            return messagebox.showwarning("Warning", "Select a row first")
        try:
            vals = self.get_values()
            sets = ", ".join(f"{f[0]} = ?" for f in self.fields)
            execute(f"UPDATE {self.table} SET {sets} WHERE {self.pk} = ?",
                    vals + [self.selected_id])
            self.refresh()
        except Exception as e:
            show_error(e)

    def delete(self):
        if self.selected_id is None:
            return messagebox.showwarning("Warning", "Select a row first")
        if not messagebox.askyesno("Confirm", "Delete the selected row?"):
            return
        try:
            execute(f"DELETE FROM {self.table} WHERE {self.pk} = ?", [self.selected_id])
            self.clear()
            self.refresh()
        except Exception as e:
            show_error(f"Can't delete (it may be used in other tables).\n\n{e}")

    def clear(self):
        self.selected_id = None
        for col, _, kind, _ in self.fields:
            w = self.widgets[col]
            w.set("") if kind == "combo" else w.delete(0, "end")

    def on_select(self, _=None):
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        self.selected_id = int(values[0])
        for (col, _, kind, _), v in zip(self.fields, values[1:]):
            w = self.widgets[col]
            if kind == "combo":
                match = [x for x in w["values"] if x.split(" - ")[0] == str(v)]
                w.set(match[0] if match else "")
            else:
                w.delete(0, "end")
                w.insert(0, v)


# ---------------------------------------------------------------- orders tab
class OrdersTab(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent, padding=10)
        self.customers, self.products = {}, {}
        self.cart = {}  # product_id -> [name, price, qty]

        # ---- new order
        top = ttk.LabelFrame(self, text="New order", padding=10)
        top.pack(fill="x")

        ttk.Label(top, text="Customer").grid(row=0, column=0, sticky="w")
        self.cb_customer = ttk.Combobox(top, state="readonly", width=30)
        self.cb_customer.grid(row=0, column=1, padx=6, pady=3)

        ttk.Label(top, text="Product").grid(row=1, column=0, sticky="w")
        self.cb_product = ttk.Combobox(top, state="readonly", width=30)
        self.cb_product.grid(row=1, column=1, padx=6, pady=3)

        ttk.Label(top, text="Quantity").grid(row=1, column=2, padx=(10, 0))
        self.qty = tk.Spinbox(top, from_=1, to=999, width=5)
        self.qty.grid(row=1, column=3, padx=6)
        ttk.Button(top, text="Add to cart", command=self.add_to_cart).grid(row=1, column=4, padx=6)

        self.cart_tree = ttk.Treeview(top, columns=("name", "price", "qty", "sub"),
                                      show="headings", height=5)
        for c, w in [("name", 200), ("price", 80), ("qty", 60), ("sub", 90)]:
            self.cart_tree.heading(c, text=c)
            self.cart_tree.column(c, width=w)
        self.cart_tree.grid(row=2, column=0, columnspan=5, sticky="ew", pady=6)

        bottom = ttk.Frame(top)
        bottom.grid(row=3, column=0, columnspan=5, sticky="ew")
        ttk.Button(bottom, text="Remove item", command=self.remove_from_cart).pack(side="left")
        ttk.Button(bottom, text="Save order", command=self.save_order).pack(side="left", padx=6)
        self.lbl_total = ttk.Label(bottom, text="Total: 0.00", font=("Segoe UI", 11, "bold"))
        self.lbl_total.pack(side="right")

        # ---- existing orders
        mid = ttk.LabelFrame(self, text="Orders", padding=10)
        mid.pack(fill="both", expand=True, pady=8)

        self.orders_tree = ttk.Treeview(mid, columns=("id", "customer", "date", "status", "total"),
                                        show="headings", height=6)
        for c, w in [("id", 50), ("customer", 160), ("date", 150), ("status", 100), ("total", 90)]:
            self.orders_tree.heading(c, text=c)
            self.orders_tree.column(c, width=w)
        self.orders_tree.pack(fill="both", expand=True)
        self.orders_tree.bind("<<TreeviewSelect>>", self.show_items)

        bar = ttk.Frame(mid)
        bar.pack(fill="x", pady=6)
        self.cb_status = ttk.Combobox(bar, values=ORDER_STATUSES, state="readonly", width=15)
        self.cb_status.pack(side="left")
        ttk.Button(bar, text="Update status", command=self.update_status).pack(side="left", padx=6)
        ttk.Button(bar, text="Delete order", command=self.delete_order).pack(side="left")

        self.items_tree = ttk.Treeview(mid, columns=("product", "qty", "price"),
                                       show="headings", height=4)
        for c in ("product", "qty", "price"):
            self.items_tree.heading(c, text=c)
        self.items_tree.pack(fill="x")

        self.refresh()

    # -- loading
    def refresh(self):
        try:
            self.customers = {f"{r[0]} - {r[1]}": r[0]
                              for r in query("SELECT customer_id, full_name FROM Customer")}
            self.cb_customer["values"] = list(self.customers)

            self.products = {}
            for pid, name, price, stock in query(
                    "SELECT product_id, product_name, price, stock FROM Product"):
                self.products[f"{pid} - {name} ({price} EGP, stock {stock})"] = (pid, name, price, stock)
            self.cb_product["values"] = list(self.products)

            self.orders_tree.delete(*self.orders_tree.get_children())
            rows = query("""SELECT T.order_id, C.full_name, T.order_date, T.status, T.total
                            FROM order_totals T JOIN Customer C ON C.customer_id = T.customer_id
                            ORDER BY T.order_id DESC""")
            for r in rows:
                self.orders_tree.insert("", "end", values=(
                    r[0], r[1], str(r[2])[:19], r[3], f"{r[4]:.2f}"))
        except Exception as e:
            show_error(e)

    # -- cart
    def add_to_cart(self):
        key = self.cb_product.get()
        if not key:
            return messagebox.showwarning("Warning", "Choose a product")
        try:
            q = int(self.qty.get())
            if q <= 0:
                raise ValueError
        except ValueError:
            return messagebox.showwarning("Warning", "Invalid quantity")
        pid, name, price, _ = self.products[key]
        if pid in self.cart:
            self.cart[pid][2] += q
        else:
            self.cart[pid] = [name, price, q]
        self.draw_cart()

    def remove_from_cart(self):
        sel = self.cart_tree.selection()
        if sel:
            self.cart.pop(int(self.cart_tree.item(sel[0], "text")), None)
            self.draw_cart()

    def draw_cart(self):
        self.cart_tree.delete(*self.cart_tree.get_children())
        total = Decimal(0)
        for pid, (name, price, q) in self.cart.items():
            sub = price * q
            total += sub
            self.cart_tree.insert("", "end", text=str(pid), values=(name, price, q, f"{sub:.2f}"))
        self.lbl_total.config(text=f"Total: {total:.2f}")

    # -- orders
    def save_order(self):
        cust = self.cb_customer.get()
        if not cust:
            return messagebox.showwarning("Warning", "Choose a customer")
        if not self.cart:
            return messagebox.showwarning("Warning", "The cart is empty")
        conn = get_conn()
        try:
            cur = conn.cursor()
            cur.execute("INSERT INTO OrderTable (customer_id) OUTPUT INSERTED.order_id VALUES (?)",
                        self.customers[cust])
            order_id = cur.fetchone()[0]
            for pid, (name, _, q) in self.cart.items():
                cur.execute("UPDATE Product SET stock = stock - ? WHERE product_id = ? AND stock >= ?",
                            q, pid, q)
                if cur.rowcount == 0:
                    raise ValueError(f"Not enough stock for '{name}'")
                cur.execute("INSERT INTO OrderItem (order_id, product_id, quantity) VALUES (?, ?, ?)",
                            order_id, pid, q)
            conn.commit()
            self.cart.clear()
            self.draw_cart()
            self.refresh()
            messagebox.showinfo("Done", f"Order #{order_id} saved")
        except Exception as e:
            conn.rollback()
            show_error(e)
        finally:
            conn.close()

    def selected_order(self):
        sel = self.orders_tree.selection()
        if not sel:
            messagebox.showwarning("Warning", "Select an order first")
            return None
        return int(self.orders_tree.item(sel[0], "values")[0])

    def show_items(self, _=None):
        sel = self.orders_tree.selection()
        if not sel:
            return
        oid = int(self.orders_tree.item(sel[0], "values")[0])
        self.cb_status.set(self.orders_tree.item(sel[0], "values")[3])
        self.items_tree.delete(*self.items_tree.get_children())
        try:
            for r in query("""SELECT P.product_name, OI.quantity, P.price
                              FROM OrderItem OI JOIN Product P ON P.product_id = OI.product_id
                              WHERE OI.order_id = ?""", [oid]):
                self.items_tree.insert("", "end", values=r)
        except Exception as e:
            show_error(e)

    def update_status(self):
        oid = self.selected_order()
        if oid is None or not self.cb_status.get():
            return
        try:
            execute("UPDATE OrderTable SET status = ? WHERE order_id = ?", [self.cb_status.get(), oid])
            self.refresh()
        except Exception as e:
            show_error(e)

    def delete_order(self):
        oid = self.selected_order()
        if oid is None or not messagebox.askyesno("Confirm", f"Delete order #{oid} and restore stock?"):
            return
        conn = get_conn()
        try:
            cur = conn.cursor()
            cur.execute("""UPDATE P SET P.stock = P.stock + OI.quantity
                           FROM Product P JOIN OrderItem OI ON OI.product_id = P.product_id
                           WHERE OI.order_id = ?""", oid)
            cur.execute("DELETE FROM OrderItem WHERE order_id = ?", oid)
            cur.execute("DELETE FROM OrderTable WHERE order_id = ?", oid)
            conn.commit()
            self.items_tree.delete(*self.items_tree.get_children())
            self.refresh()
        except Exception as e:
            conn.rollback()
            show_error(e)
        finally:
            conn.close()


# ---------------------------------------------------------------- main window
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cafe Management - DB1")
        self.geometry("860x760")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)

        self.tabs = [
            OrdersTab(nb),
            CrudTab(nb, "Customer", "customer_id", [
                ("full_name", "Full name", "text", True),
                ("phone", "Phone", "text", False),
                ("address", "Address", "text", False)]),
            CrudTab(nb, "Category", "category_id", [
                ("category_name", "Category name", "text", True)]),
            CrudTab(nb, "Product", "product_id", [
                ("product_name", "Product name", "text", True),
                ("price", "Price", "decimal", True),
                ("stock", "Stock", "int", True),
                ("category_id", "Category", "combo", True)],
                combo_sql="SELECT category_id, category_name FROM Category"),
        ]
        for tab, title in zip(self.tabs, ["Orders", "Customers", "Categories", "Products"]):
            nb.add(tab, text=title)
        nb.bind("<<NotebookTabChanged>>", lambda e: [t.refresh() for t in self.tabs])


if __name__ == "__main__":
    try:
        get_conn().close()
    except Exception as err:
        messagebox.showerror("Connection failed", f"Can't connect to SQL Server:\n\n{err}")
        raise SystemExit
    App().mainloop()
