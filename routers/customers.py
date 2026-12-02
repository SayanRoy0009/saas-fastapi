from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from database import get_db, log_activity
from dependencies import render_template, require_admin
from utils.export import rows_to_csv_response

router = APIRouter(tags=["Customers"])


def _build_customer_filters(request: Request) -> tuple[str, list, str]:
    search = request.query_params.get("search", "").strip()
    subscription = request.query_params.get("subscription", "").strip()
    sort_order = request.query_params.get("sort", "desc").lower()
    date_start = request.query_params.get("date_start", "").strip()
    date_end = request.query_params.get("date_end", "").strip()

    where_clauses = []
    params = []

    if search:
        like = f"%{search}%"
        where_clauses.append("(u.username LIKE %s OR u.email LIKE %s OR p.name LIKE %s)")
        params += [like] * 3

    if subscription:
        if subscription.lower() == "free":
            where_clauses.append("s.plan_id IS NULL")
        else:
            where_clauses.append("p.name = %s")
            params.append(subscription)

    if date_start:
        where_clauses.append("DATE(u.created_at) >= %s")
        params.append(date_start)

    if date_end:
        where_clauses.append("DATE(u.created_at) <= %s")
        params.append(date_end)

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    sort_dir = "ASC" if sort_order == "asc" else "DESC"
    return where_sql, params, sort_dir


@router.get("/customers", response_class=HTMLResponse)
def customers(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        page = 1

    per_page = 10
    offset = (page - 1) * per_page
    where_sql, params, sort_dir = _build_customer_filters(request)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT COUNT(*) AS total
            FROM users u
            LEFT JOIN subscriptions s ON s.user_id = u.id
            LEFT JOIN plans p ON p.id = s.plan_id
            {where_sql}
            """,
            params,
        )
        total = cursor.fetchone()["total"]
        total_pages = (total + per_page - 1) // per_page if total > 0 else 1

        cursor.execute(
            f"""
            SELECT u.id, u.username, u.email, u.created_at,
                   CASE WHEN s.plan_id IS NULL THEN 'Free' ELSE p.name END AS subscription_type
            FROM users u
            LEFT JOIN subscriptions s ON s.user_id = u.id
            LEFT JOIN plans p ON p.id = s.plan_id
            {where_sql}
            ORDER BY u.created_at {sort_dir}
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
        customer_rows = cursor.fetchall()

        return render_template(
            request,
            "saas-customers.html",
            {
                "customers": customer_rows,
                "current_page": page,
                "total_pages": total_pages,
                "prev_page": page - 1 if page > 1 else None,
                "next_page": page + 1 if page < total_pages else None,
            },
        )
    finally:
        cursor.close()
        conn.close()


@router.get("/customers/export")
def export_customers_csv(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    where_sql, params, sort_dir = _build_customer_filters(request)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT u.id, u.username, u.email, u.role, u.created_at,
                   CASE WHEN s.plan_id IS NULL THEN 'Free' ELSE p.name END AS subscription_type
            FROM users u
            LEFT JOIN subscriptions s ON s.user_id = u.id
            LEFT JOIN plans p ON p.id = s.plan_id
            {where_sql}
            ORDER BY u.created_at {sort_dir}
            """,
            params,
        )
        rows = cursor.fetchall()
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "CSV_EXPORT",
            target="customers.csv",
            details=f"Exported {len(rows)} customer records",
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    csv_rows = [
        [r["id"], r["username"], r["email"], r["role"], r["subscription_type"], r["created_at"]]
        for r in rows
    ]
    return rows_to_csv_response(
        "customers.csv",
        ["ID", "Username", "Email", "Role", "Subscription", "Joined At"],
        csv_rows,
    )


@router.get("/customers/{user_id}", response_class=HTMLResponse)
def customer_detail(user_id: int, request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            """
            SELECT u.id, u.username, u.email, u.role, u.created_at,
                   s.id AS subscription_id, s.start_date,
                   COALESCE(p.name, 'Free') AS plan_name,
                   COALESCE(p.price, 0.00) AS plan_price,
                   p.max_projects, p.max_team_size
            FROM users u
            LEFT JOIN subscriptions s ON s.user_id = u.id
            LEFT JOIN plans p ON p.id = s.plan_id
            WHERE u.id = %s
            """,
            (user_id,),
        )
        customer = cursor.fetchone()
        if not customer:
            return render_template(
                request,
                "404.html",
                {"error_message": f"Customer #{user_id} was not found."},
                status_code=404,
            )

        invoices = []
        try:
            cursor.execute(
                """
                SELECT id, invoice_number, plan_name, amount, status, issued_at, due_date
                FROM invoices
                WHERE user_id = %s
                ORDER BY issued_at DESC
                """,
                (user_id,),
            )
            invoices = cursor.fetchall()
        except Exception:
            invoices = []

        return render_template(
            request,
            "saas-customer-detail.html",
            {"customer": customer, "invoices": invoices},
        )
    finally:
        cursor.close()
        conn.close()
