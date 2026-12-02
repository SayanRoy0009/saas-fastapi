from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from database import get_db
from dependencies import render_template, require_admin

router = APIRouter(tags=["Dashboard"])


@router.get("/health")
def health_check():
    """Lightweight liveness and database connectivity check."""
    db_status = "ok"
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        cursor.close()
        conn.close()
    except Exception:
        db_status = "unavailable"
    return JSONResponse({"status": "ok", "database": db_status})


@router.get("/dashboard", response_class=HTMLResponse)
def dashboard(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) AS total_customers FROM users")
        total_customers = cursor.fetchone()["total_customers"]

        cursor.execute("SELECT COUNT(*) AS active_subs FROM subscriptions WHERE plan_id IS NOT NULL")
        active_subs = cursor.fetchone()["active_subs"]

        cursor.execute("SELECT COUNT(*) AS incomplete_subs FROM subscriptions WHERE plan_id IS NULL")
        incomplete_subs = cursor.fetchone()["incomplete_subs"]

        cursor.execute("SELECT COUNT(*) AS total_plans FROM plans")
        total_plans = cursor.fetchone()["total_plans"]

        cursor.execute("""
            SELECT MONTH(created_at) AS month, COUNT(*) AS user_count
            FROM users
            GROUP BY MONTH(created_at)
        """)
        user_data = cursor.fetchall()

        cursor.execute("""
            SELECT MONTH(start_date) AS month, COUNT(*) AS subscription_count
            FROM subscriptions
            WHERE plan_id IS NOT NULL
            GROUP BY MONTH(start_date)
        """)
        sub_data = cursor.fetchall()

        return render_template(
            request,
            "saas-dashboard.html",
            {
                "total_customers": total_customers,
                "active_subs": active_subs,
                "incomplete_subs": incomplete_subs,
                "total_plans": total_plans,
                "user_data": user_data,
                "sub_data": sub_data,
            },
        )
    finally:
        cursor.close()
        conn.close()
