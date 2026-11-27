import os
import sqlite3
from datetime import datetime
import openpyxl
from dotenv import load_dotenv

load_dotenv()

EXCEL_PATH = os.getenv("EXCEL_PATH", "sample_factory-bce44134.xlsx")
DB_PATH = os.getenv("DB_PATH", "jowy_factory.db")


def to_date_str(val) -> str:
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if val is None:
        return datetime.now().strftime("%Y-%m-%d")
    return str(val).split(" ")[0]


def init_database():
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    wb = openpyxl.load_workbook(EXCEL_PATH, data_only=True)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE products (
            code TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            sale_price REAL NOT NULL,
            reorder_level INTEGER NOT NULL
        );

        CREATE TABLE customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            customer_type TEXT,
            phone TEXT,
            notes TEXT
        );

        CREATE TABLE production_orders (
            order_code TEXT PRIMARY KEY,
            product_code TEXT NOT NULL,
            planned_qty INTEGER,
            cut_qty INTEGER,
            sewn_qty INTEGER,
            finished_qty INTEGER,
            warehouse_in_qty INTEGER NOT NULL DEFAULT 0,
            waste_qty INTEGER DEFAULT 0,
            warehouse_in_date TEXT,
            notes TEXT,
            FOREIGN KEY (product_code) REFERENCES products(code)
        );

        CREATE TABLE sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sale_date TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            product_code TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            FOREIGN KEY (product_code) REFERENCES products(code)
        );

        CREATE TABLE returns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            return_date TEXT NOT NULL,
            customer_name TEXT NOT NULL,
            product_code TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            total_amount REAL NOT NULL,
            FOREIGN KEY (product_code) REFERENCES products(code)
        );

        CREATE TABLE worker_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            worker_name TEXT NOT NULL,
            work_date TEXT NOT NULL,
            item_code TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            piece_rate REAL NOT NULL,
            wage_due REAL NOT NULL,
            advance_paid REAL DEFAULT 0,
            notes TEXT
        );
        """
    )

    # 1. Load Products & Customers from "الإعدادات والأسعار"
    ws_settings = wb["الإعدادات والأسعار"]
    for r in range(5, 20):
        code = ws_settings.cell(r, 1).value
        name = ws_settings.cell(r, 2).value
        price = ws_settings.cell(r, 3).value
        reorder = ws_settings.cell(r, 4).value
        if code and name:
            cur.execute(
                "INSERT INTO products (code, name, sale_price, reorder_level) VALUES (?, ?, ?, ?)",
                (str(code).strip(), str(name).strip(), float(price or 0), int(reorder or 0)),
            )

    for r in range(24, 40):
        c_name = ws_settings.cell(r, 1).value
        c_type = ws_settings.cell(r, 2).value
        c_phone = ws_settings.cell(r, 3).value
        c_notes = ws_settings.cell(r, 4).value
        if c_name:
            cur.execute(
                "INSERT INTO customers (name, customer_type, phone, notes) VALUES (?, ?, ?, ?)",
                (str(c_name).strip(), str(c_type or ""), str(c_phone or ""), str(c_notes or "")),
            )

    # 2. Load Production Orders from "تتبع الإنتاج"
    ws_prod = wb["تتبع الإنتاج"]
    for r in range(4, ws_prod.max_row + 1):
        order_code = ws_prod.cell(r, 1).value
        p_code = ws_prod.cell(r, 2).value
        if order_code and p_code:
            cur.execute(
                """
                INSERT INTO production_orders
                (order_code, product_code, planned_qty, cut_qty, sewn_qty, finished_qty,
                 warehouse_in_qty, waste_qty, warehouse_in_date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(order_code).strip(),
                    str(p_code).strip(),
                    int(ws_prod.cell(r, 3).value or 0),
                    int(ws_prod.cell(r, 4).value or 0),
                    int(ws_prod.cell(r, 5).value or 0),
                    int(ws_prod.cell(r, 6).value or 0),
                    int(ws_prod.cell(r, 7).value or 0),
                    int(ws_prod.cell(r, 8).value or 0),
                    to_date_str(ws_prod.cell(r, 9).value),
                    str(ws_prod.cell(r, 10).value or ""),
                ),
            )

    # 3. Load Sales from "حركة التوزيع"
    ws_sales = wb["حركة التوزيع"]
    for r in range(4, ws_sales.max_row + 1):
        p_code = ws_sales.cell(r, 4).value
        qty = ws_sales.cell(r, 5).value
        if p_code and qty:
            unit_price = float(ws_sales.cell(r, 6).value or 0)
            total = float(ws_sales.cell(r, 7).value or (int(qty) * unit_price))
            cur.execute(
                """
                INSERT INTO sales (sale_date, customer_name, product_code, quantity, unit_price, total_amount)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    to_date_str(ws_sales.cell(r, 2).value),
                    str(ws_sales.cell(r, 3).value or "عميل نقدي").strip(),
                    str(p_code).strip(),
                    int(qty),
                    unit_price,
                    total,
                ),
            )

    # 4. Load Returns from "المرتجعات"
    ws_ret = wb["المرتجعات"]
    for r in range(4, ws_ret.max_row + 1):
        p_code = ws_ret.cell(r, 4).value
        qty = ws_ret.cell(r, 5).value
        if p_code and qty:
            unit_price = float(ws_ret.cell(r, 6).value or 0)
            total = float(ws_ret.cell(r, 7).value or (int(qty) * unit_price))
            cur.execute(
                """
                INSERT INTO returns (return_date, customer_name, product_code, quantity, unit_price, total_amount)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    to_date_str(ws_ret.cell(r, 2).value),
                    str(ws_ret.cell(r, 3).value or "").strip(),
                    str(p_code).strip(),
                    int(qty),
                    unit_price,
                    total,
                ),
            )

    # 5. Load Worker Logs from "العمال والإنتاج"
    ws_workers = wb["العمال والإنتاج"]
    for r in range(4, ws_workers.max_row + 1):
        w_name = ws_workers.cell(r, 1).value
        item_code = ws_workers.cell(r, 3).value
        qty = ws_workers.cell(r, 4).value
        if w_name and item_code and qty:
            rate = float(ws_workers.cell(r, 5).value or 0)
            wage = float(ws_workers.cell(r, 6).value or (int(qty) * rate))
            adv = float(ws_workers.cell(r, 7).value or 0)
            cur.execute(
                """
                INSERT INTO worker_logs
                (worker_name, work_date, item_code, quantity, piece_rate, wage_due, advance_paid, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(w_name).strip(),
                    to_date_str(ws_workers.cell(r, 2).value),
                    str(item_code).strip(),
                    int(qty),
                    rate,
                    wage,
                    adv,
                    str(ws_workers.cell(r, 8).value or ""),
                ),
            )

    conn.commit()
    conn.close()
    print(f"Database initialized successfully at '{DB_PATH}' from '{EXCEL_PATH}'.")


if __name__ == "__main__":
    init_database()