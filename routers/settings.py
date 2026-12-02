from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from werkzeug.security import check_password_hash, generate_password_hash

from database import fetch_app_settings, get_db, log_activity
from dependencies import flash, render_template, require_admin

router = APIRouter(tags=["Settings"])


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        app_settings = fetch_app_settings(cursor)
        cursor.execute(
            "SELECT id, username, email, role, created_at FROM users WHERE username = %s",
            (request.session.get("username"),),
        )
        admin_user = cursor.fetchone()
        return render_template(
            request,
            "saas-settings.html",
            {
                "settings": app_settings,
                "admin_user": admin_user,
                "brand_name": app_settings.get("company_name", "MySaaS"),
            },
        )
    finally:
        cursor.close()
        conn.close()


@router.post("/settings/preferences")
async def update_preferences(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    form = await request.form()
    updates = {
        "company_name": form.get("company_name", "MySaaS").strip() or "MySaaS",
        "support_email": form.get("support_email", "support@mysaas.local").strip(),
        "currency": form.get("currency", "USD").strip(),
        "items_per_page": form.get("items_per_page", "10").strip(),
        "maintenance_mode": "true" if form.get("maintenance_mode") == "on" else "false",
    }

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        for key, value in updates.items():
            cursor.execute(
                """
                INSERT INTO app_settings (setting_key, setting_value)
                VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE setting_value = VALUES(setting_value)
                """,
                (key, value),
            )
        log_activity(
            cursor,
            request.session.get("username", "admin"),
            "SETTINGS_UPDATED",
            target="app_settings",
            details=f"Updated portal preferences ({updates['company_name']}, {updates['currency']})",
        )
        conn.commit()
        flash(request, "Portal preferences saved successfully.")
        return RedirectResponse(url="/settings", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.post("/settings/password")
async def update_admin_password(request: Request):
    redirect = require_admin(request)
    if redirect:
        return redirect

    form = await request.form()
    current_pw = form.get("current_password", "")
    new_pw = form.get("new_password", "")
    confirm_pw = form.get("confirm_password", "")

    if not new_pw or new_pw != confirm_pw:
        flash(request, "New passwords do not match.")
        return RedirectResponse(url="/settings", status_code=status.HTTP_303_SEE_OTHER)

    username = request.session.get("username")
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, password FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()
        if not user or not check_password_hash(user["password"], current_pw):
            flash(request, "Current password is incorrect.")
            return RedirectResponse(url="/settings", status_code=status.HTTP_303_SEE_OTHER)

        cursor.execute(
            "UPDATE users SET password = %s WHERE id = %s",
            (generate_password_hash(new_pw), user["id"]),
        )
        log_activity(
            cursor,
            username,
            "PASSWORD_CHANGED",
            target=username,
            details="Admin password updated from Settings",
        )
        conn.commit()
        flash(request, "Password updated successfully.")
        return RedirectResponse(url="/settings", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()
