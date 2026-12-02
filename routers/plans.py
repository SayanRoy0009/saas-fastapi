from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from database import get_db, log_activity
from dependencies import flash, render_template, require_admin

router = APIRouter(tags=["Plans"])


@router.get("/plans", response_class=HTMLResponse)
def plans(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM plans")
        plans_list = cursor.fetchall()
        return render_template(request, "saas-plans.html", {"plans": plans_list})
    finally:
        cursor.close()
        conn.close()


@router.post("/plans/add")
async def add_plan(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    form = await request.form()
    name = form.get("name")
    price = form.get("price")
    description = form.get("description")
    max_projects = form.get("max_projects")
    max_team_size = form.get("max_team_size")
    target_user = form.get("target_user")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            INSERT INTO plans (name, price, description, max_projects, max_team_size, target_user)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (name, price, description, max_projects, max_team_size, target_user))
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "PLAN_CREATED",
            target=str(name),
            details=f"Price ${price}/mo, {max_projects} projects",
        )
        conn.commit()
        flash(request, "New plan added successfully.")
        return RedirectResponse(url="/plans", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.post("/plans/edit/{plan_id}")
async def edit_plan(plan_id: int, request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    form = await request.form()
    name = form.get("name")
    price = form.get("price")
    description = form.get("description")
    max_projects = form.get("max_projects")
    max_team_size = form.get("max_team_size")
    target_user = form.get("target_user")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("""
            UPDATE plans
            SET name=%s, price=%s, description=%s,
                max_projects=%s, max_team_size=%s, target_user=%s
            WHERE id=%s
        """, (name, price, description, max_projects, max_team_size, target_user, plan_id))
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "PLAN_UPDATED",
            target=str(name),
            details=f"Updated plan #{plan_id} (${price}/mo)",
        )
        conn.commit()
        flash(request, "Plan updated successfully.")
        return RedirectResponse(url="/plans", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.post("/plans/delete/{plan_id}")
def delete_plan(plan_id: int, request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("DELETE FROM plans WHERE id = %s", (plan_id,))
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "PLAN_DELETED",
            target=f"Plan #{plan_id}",
            details="Removed subscription plan",
        )
        conn.commit()
        flash(request, "Plan deleted successfully.")
        return RedirectResponse(url="/plans", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()
