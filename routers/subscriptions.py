import math
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from database import get_db, log_activity
from dependencies import render_template, require_admin
from utils.export import rows_to_csv_response

router = APIRouter(tags=["Subscriptions"])


def _build_subscription_filters(request: Request) -> tuple[str, list]:
    search = request.query_params.get("search", "").strip()
    plan_filter = request.query_params.get("plan", "").strip()
    date_start = request.query_params.get("date_start", "").strip()
    date_end = request.query_params.get("date_end", "").strip()

    where_clauses = []
    params = []

    if search:
        where_clauses.append("(u.username LIKE %s OR u.email LIKE %s OR p.name LIKE %s)")
        params += [f"%{search}%"] * 3

    if plan_filter:
        where_clauses.append("(p.name = %s OR (p.name IS NULL AND %s = 'Free'))")
        params += [plan_filter, plan_filter]

    if date_start:
        where_clauses.append("s.start_date >= %s")
        params.append(date_start)

    if date_end:
        where_clauses.append("s.start_date <= %s")
        params.append(date_end)

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""
    return where_sql, params


@router.get("/subscriptions", response_class=HTMLResponse)
def subscriptions(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        page = 1

    per_page = 5
    offset = (page - 1) * per_page
    where_sql, params = _build_subscription_filters(request)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT COUNT(*) AS total_count
            FROM subscriptions s
            LEFT JOIN plans p ON p.id = s.plan_id
            LEFT JOIN users u ON u.id = s.user_id
            {where_sql}
            """,
            params,
        )
        total_count = cursor.fetchone()["total_count"]
        total_pages = math.ceil(total_count / per_page) if total_count else 1

        cursor.execute(
            f"""
            SELECT p.name AS plan_name, u.id AS user_id, u.username, u.email, s.start_date
            FROM subscriptions s
            LEFT JOIN plans p ON p.id = s.plan_id
            LEFT JOIN users u ON u.id = s.user_id
            {where_sql}
            ORDER BY s.start_date DESC
            LIMIT %s OFFSET %s
            """,
            list(params) + [per_page, offset],
        )
        details = cursor.fetchall()

        cursor.execute("""
            SELECT MONTH(start_date) AS month,
                   CASE WHEN plan_id IS NULL THEN 'Free' ELSE p.name END AS plan_name,
                   COUNT(*) AS count
            FROM subscriptions s
            LEFT JOIN plans p ON p.id = s.plan_id
            GROUP BY MONTH(start_date), plan_name
            ORDER BY MONTH(start_date)
        """)
        raw = cursor.fetchall()

        months = list(range(1, 13))
        plan_names = sorted(list(set(row["plan_name"] for row in raw))) if raw else ["Free", "Basic", "Pro", "Premium"]
        plan_data = {plan: [0] * 12 for plan in plan_names}

        for row in raw:
            m = row["month"] - 1
            if 0 <= m < 12 and row["plan_name"] in plan_data:
                plan_data[row["plan_name"]][m] = row["count"]

        return render_template(
            request,
            "saas-subscriptions.html",
            {
                "current_page": page,
                "total_pages": total_pages,
                "plan_names": plan_names,
                "plan_data": plan_data,
                "months": months,
                "details": details,
            },
        )
    finally:
        cursor.close()
        conn.close()


@router.get("/subscriptions/export")
def export_subscriptions_csv(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    where_sql, params = _build_subscription_filters(request)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            f"""
            SELECT s.id, COALESCE(p.name, 'Free') AS plan_name, u.username, u.email, s.start_date
            FROM subscriptions s
            LEFT JOIN plans p ON p.id = s.plan_id
            LEFT JOIN users u ON u.id = s.user_id
            {where_sql}
            ORDER BY s.start_date DESC
            """,
            params,
        )
        rows = cursor.fetchall()
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "CSV_EXPORT",
            target="subscriptions.csv",
            details=f"Exported {len(rows)} subscription records",
        )
        conn.commit()
    finally:
        cursor.close()
        conn.close()

    csv_rows = [
        [r["id"], r["plan_name"], r["username"], r["email"], r["start_date"]]
        for r in rows
    ]
    return rows_to_csv_response(
        "subscriptions.csv",
        ["Subscription ID", "Plan", "Username", "Email", "Start Date"],
        csv_rows,
    )
