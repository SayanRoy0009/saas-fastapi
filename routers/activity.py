import math
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse

from database import get_db
from dependencies import render_template, require_admin

router = APIRouter(tags=["Activity"])


@router.get("/activity", response_class=HTMLResponse)
def activity_log(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    try:
        page = max(1, int(request.query_params.get("page", 1)))
    except ValueError:
        page = 1

    per_page = 12
    offset = (page - 1) * per_page
    search = request.query_params.get("search", "").strip()
    action_filter = request.query_params.get("action", "").strip()

    where_clauses = []
    params = []

    if search:
        like = f"%{search}%"
        where_clauses.append("(actor LIKE %s OR action LIKE %s OR target LIKE %s OR details LIKE %s)")
        params += [like] * 4

    if action_filter:
        where_clauses.append("action = %s")
        params.append(action_filter)

    where_sql = "WHERE " + " AND ".join(where_clauses) if where_clauses else ""

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT DISTINCT action FROM activity_logs ORDER BY action ASC")
        action_types = [r["action"] for r in cursor.fetchall()]

        cursor.execute(f"SELECT COUNT(*) AS total FROM activity_logs {where_sql}", params)
        total = cursor.fetchone()["total"]
        total_pages = math.ceil(total / per_page) if total else 1

        cursor.execute(
            f"""
            SELECT id, actor, action, target, details, created_at
            FROM activity_logs
            {where_sql}
            ORDER BY created_at DESC, id DESC
            LIMIT %s OFFSET %s
            """,
            params + [per_page, offset],
        )
        logs = cursor.fetchall()

        return render_template(
            request,
            "saas-activity.html",
            {
                "logs": logs,
                "action_types": action_types,
                "current_page": page,
                "total_pages": total_pages,
                "prev_page": page - 1 if page > 1 else None,
                "next_page": page + 1 if page < total_pages else None,
            },
        )
    finally:
        cursor.close()
        conn.close()
