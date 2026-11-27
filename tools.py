import os
import sqlite3
from datetime import datetime
from typing import Optional

DB_PATH = os.getenv("DB_PATH", "jowy_factory.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def resolve_product(cur, query: str):
    """Find product by code (e.g. T001) or partial Arabic name (e.g. كلاسيك, جاكيت)."""
    q = query.strip()
    cur.execute(
        """
        SELECT code, name, sale_price, reorder_level
        FROM products
        WHERE UPPER(code) = UPPER(?) OR name LIKE ?
        """,
        (q, f"%{q}%"),
    )
    return cur.fetchall()


def compute_stock_rows(cur, product_code: Optional[str] = None):
    where_clause = "WHERE p.code = ?" if product_code else ""
    params = (product_code,) if product_code else ()
    cur.execute(
        f"""
        SELECT
            p.code,
            p.name,
            p.sale_price,
            p.reorder_level,
            COALESCE((SELECT SUM(warehouse_in_qty) FROM production_orders WHERE product_code = p.code), 0) AS total_in,
            COALESCE((SELECT SUM(quantity) FROM sales WHERE product_code = p.code), 0) AS total_sold,
            COALESCE((SELECT SUM(quantity) FROM returns WHERE product_code = p.code), 0) AS total_returned
        FROM products p
        {where_clause}
        ORDER BY p.code
        """,
        params,
    )
    results = []
    for r in cur.fetchall():
        current_stock = r["total_in"] - r["total_sold"] + r["total_returned"]
        needs_reorder = current_stock <= r["reorder_level"]
        results.append(
            {
                "code": r["code"],
                "name": r["name"],
                "sale_price_egp": r["sale_price"],
                "warehouse_in": r["total_in"],
                "sold": r["total_sold"],
                "returned": r["total_returned"],
                "current_stock": current_stock,
                "reorder_level": r["reorder_level"],
                "status": "محتاج إعادة طلب" if needs_reorder else "متاح",
            }
        )
    return results


def get_inventory_status(product_query: Optional[str] = None) -> dict:
    """Check current stock levels for all products or a specific product."""
    conn = get_conn()
    cur = conn.cursor()
    try:
        if product_query:
            matches = resolve_product(cur, product_query)
            if not matches:
                cur.execute("SELECT code, name FROM products")
                available = [f"{r['name']} ({r['code']})" for r in cur.fetchall()]
                return {"error": f"الصنف '{product_query}' مش موجود. الأصناف المتاحة: {', '.join(available)}"}
            rows = []
            for m in matches:
                rows.extend(compute_stock_rows(cur, m["code"]))
            return {"items": rows}
        return {"items": compute_stock_rows(cur)}
    finally:
        conn.close()


def get_sales_summary(
    date_filter: Optional[str] = None,
    customer_query: Optional[str] = None,
    product_query: Optional[str] = None,
) -> dict:
    """
    Query sales summary.
    - date_filter: 'today', 'all', or 'YYYY-MM-DD'
    """
    conn = get_conn()
    cur = conn.cursor()
    try:
        conditions = []
        params = []

        if date_filter and date_filter.lower() != "all":
            target_date = datetime.now().strftime("%Y-%m-%d") if date_filter.lower() == "today" else date_filter
            conditions.append("s.sale_date = ?")
            params.append(target_date)

        if customer_query:
            conditions.append("s.customer_name LIKE ?")
            params.append(f"%{customer_query.strip()}%")

        if product_query:
            conditions.append("(UPPER(s.product_code) = UPPER(?) OR p.name LIKE ?)")
            params.extend([product_query.strip(), f"%{product_query.strip()}%"])

        where_sql = f"WHERE {' AND '.join(conditions)}" if conditions else ""

        cur.execute(
            f"""
            SELECT
                s.id,
                s.sale_date,
                s.customer_name,
                s.product_code,
                p.name AS product_name,
                s.quantity,
                s.unit_price,
                s.total_amount
            FROM sales s
            LEFT JOIN products p ON s.product_code = p.code
            {where_sql}
            ORDER BY s.sale_date DESC, s.id DESC
            """,
            params,
        )
        rows = [dict(r) for r in cur.fetchall()]
        total_qty = sum(r["quantity"] for r in rows)
        total_revenue = sum(r["total_amount"] for r in rows)

        return {
            "filter_applied": date_filter or "all",
            "transactions_count": len(rows),
            "total_pieces_sold": total_qty,
            "total_sales_egp": total_revenue,
            "recent_transactions": rows[:10],
        }
    finally:
        conn.close()


def record_sale(
    product_query: str,
    quantity: int,
    customer_name: str = "عميل مباشر",
    sale_date: Optional[str] = None,
) -> dict:
    """Record a new sale in SQLite, validate stock availability, and return updated stock."""
    if quantity <= 0:
        return {"error": "الكمية لازم تكون أكبر من صفر."}

    conn = get_conn()
    cur = conn.cursor()
    try:
        matches = resolve_product(cur, product_query)
        if not matches:
            cur.execute("SELECT code, name FROM products")
            available = [f"{r['name']} ({r['code']})" for r in cur.fetchall()]
            return {"error": f"مش لاقي صنف بالاسم ده '{product_query}'. الأصناف المتاحة: {', '.join(available)}"}
        if len(matches) > 1:
            names = [f"{m['name']} ({m['code']})" for m in matches]
            return {"error": f"في أكتر من صنف مطابق: {', '.join(names)}. حدد الصنف بالظبط."}

        product = matches[0]
        stock_info = compute_stock_rows(cur, product["code"])[0]
        available_stock = stock_info["current_stock"]

        if quantity > available_stock:
            return {
                "error": f"الرصيد في المخزن مش كفاية لـ {product['name']} ({product['code']}). المتاح حاليًا {available_stock} قطعة فقط، والمطلوب {quantity}."
            }

        # Match existing customer name if partial match exists
        cur.execute("SELECT name FROM customers WHERE name LIKE ?", (f"%{customer_name.strip()}%",))
        cust_row = cur.fetchone()
        final_customer = cust_row["name"] if cust_row else customer_name.strip()

        final_date = sale_date if sale_date else datetime.now().strftime("%Y-%m-%d")
        unit_price = float(product["sale_price"])
        total_amount = quantity * unit_price

        cur.execute(
            """
            INSERT INTO sales (sale_date, customer_name, product_code, quantity, unit_price, total_amount)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (final_date, final_customer, product["code"], quantity, unit_price, total_amount),
        )
        sale_id = cur.lastrowid
        conn.commit()

        new_stock = available_stock - quantity
        return {
            "status": "success",
            "sale_id": sale_id,
            "date": final_date,
            "customer": final_customer,
            "product_code": product["code"],
            "product_name": product["name"],
            "quantity": quantity,
            "unit_price_egp": unit_price,
            "total_amount_egp": total_amount,
            "remaining_stock": new_stock,
            "reorder_alert": new_stock <= product["reorder_level"],
        }
    finally:
        conn.close()


def get_factory_overview() -> dict:
    """High-level KPIs: gross sales, returns, net sales, worker wages, customer balances."""
    conn = get_conn()
    cur = conn.cursor()
    try:
        cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM sales")
        gross_sales = cur.fetchone()[0]

        cur.execute("SELECT COALESCE(SUM(total_amount), 0) FROM returns")
        total_returns = cur.fetchone()[0]

        cur.execute("SELECT COALESCE(SUM(wage_due), 0), COALESCE(SUM(advance_paid), 0) FROM worker_logs")
        wages, advances = cur.fetchone()

        cur.execute(
            """
            SELECT
                c.name,
                COALESCE((SELECT SUM(total_amount) FROM sales WHERE customer_name = c.name), 0) AS sold,
                COALESCE((SELECT SUM(total_amount) FROM returns WHERE customer_name = c.name), 0) AS returned
            FROM customers c
            """
        )
        customers = [
            {"customer": r["name"], "sales_egp": r["sold"], "returns_egp": r["returned"], "net_due_egp": r["sold"] - r["returned"]}
            for r in cur.fetchall()
        ]

        return {
            "gross_sales_egp": gross_sales,
            "total_returns_egp": total_returns,
            "net_sales_egp": gross_sales - total_returns,
            "worker_wages_due_egp": wages,
            "worker_advances_egp": advances,
            "customer_statements": customers,
        }
    finally:
        conn.close()