import math
from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from database import get_db, log_activity
from dependencies import flash, render_template, require_admin
from utils.export import rows_to_csv_response

router = APIRouter(tags=["Invoices"])


def _build_invoice_filters(request: Request) -> tuple[str, list]:
    search = request.query_params.get("search", "").strip()
    inv_status = request.query_params.get("status", "").strip().lower()

    where_clauses = []
    params = []

    if search:
        like = f"%{search}%"
        where_clauses.append("(i.invoice_number LIKE %s OR u.username LIKE %s OR u.email LIKE %s OR i.plan_name LIKE %s)")
        params += [like] * 4

    if inv_status in {"paid", "pending", "overdue", "refunded"}:
        where_clauses.append("i.status = %s")
        params.append(inv_status)

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    return where_sql, params


@router.get("/invoices", response_class=HTMLResponse)
def invoices(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        page = 1

    per_page = 10
    offset = (page - 1) * per_page
    where_sql, params = _build_invoice_filters(request)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            SELECT
                COALESCE(SUM(CASE WHEN status = 'paid' THEN amount ELSE 0 END), 0) AS paid_revenue,
                COALESCE(SUM(CASE WHEN status = 'paid' THEN 1 ELSE 0 END), 0) AS paid_count,
                COALESCE(SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), 0) AS pending_count,
                COALESCE(SUM(CASE WHEN status = 'overdue' THEN 1 ELSE 0 END), 0) AS overdue_count
            FROM invoices
        """)
        summary = cursor.fetchone()

        cursor.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM invoices i
            LEFT JOIN users u ON u.id = i.user_id
            {where_sql}
            """,
            params,
        )
        total = cursor.fetchone()["total"]
        total_pages = math.ceil(total / per_page) if total else 1

        cursor.execute(
            f"""
            SELECT i.id, i.invoice_number, i.user_id, u.username, u.email,
                   i.plan_name, i.amount, i.status, i.issued_at, i.due_date
            FROM invoices i
            LEFT JOIN users u ON u.id = i.user_id
            {where_sql}
            ORDER BY i.issued_at DESC, i.id DESC
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
        invoice_rows = cursor.fetchall()

        return render_template(
            request,
            "saas-invoices.html",
            {
                "summary": summary,
                "invoices": invoice_rows,
                "current_page": page,
                "total_pages": total_pages,
                "prev_page": page - 1 if page > 1 else None,
                "next_page": page + 1 if page < total_pages else None,
            },
        )
    finally:
        cursor.close()
        conn.close()


@router.post("/invoices/mark-paid/{invoice_id}")
def mark_invoice_paid(invoice_id: int, request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT invoice_number FROM invoices WHERE id = %s", (invoice_id,))
        row = cursor.fetchone()
        if row:
            cursor.execute("UPDATE invoices SET status = 'paid' WHERE id = %s", (invoice_id,))
            log_activity(
                cursor,
                request.session.get("username", "admin"),
                "INVOICE_PAID",
                target=row["invoice_number"],
                details=f"Marked invoice #{invoice_id} as paid",
            )
            conn.commit()
            flash(request, f"Invoice {row['invoice_number']} marked as paid.")
        return RedirectResponse(url="/invoices", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.get("/invoices/export")
def export_invoices_csv(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    where_sql, params = _build_invoice_filters(request)
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT i.invoice_number, u.username, u.email, i.plan_name,
                   i.amount, i.status, i.issued_at, i.due_date
            FROM invoices i
            LEFT JOIN users u ON u.id = i.user_id
            {where_sql}
            ORDER BY i.issued_at DESC
            """,
            params,
        )
        rows = cursor.fetchall()
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "CSV_EXPORT",
            target="invoices.csv",
            details=f"Exported {len(rows)} invoice records",
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    csv_rows = [
        [r["invoice_number"], r["username"], r["email"], r["plan_name"], r["amount"], r["status"], r["issued_at"], r["due_date"]]
        for r in rows
    ]
    return rows_to_csv_response(
        "invoices.csv",
        ["Invoice #", "Customer", "Email", "Plan", "Amount", "Status", "Issued At", "Due Date"],
        csv_rows,
    )
