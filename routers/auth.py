from fastapi import APIRouter, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db, log_activity
from dependencies import flash, render_template

router = APIRouter(tags=["Auth"])


@router.get("/")
def home(request: Request):
    if "username" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)


@router.get("/register", response_class=HTMLResponse)
def register_page(request: Request):
    if "username" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return render_template(request, "saas-register.html")


@router.post("/register")
async def register(request: Request):
    if "username" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

    form = await request.form()
    username = form.get("username", "").strip()
    email = form.get("email", "").strip()
    raw_password = form.get("password", "")
    hashed_password = generate_password_hash(raw_password)

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s OR email = %s", (username, email))
        if cursor.fetchone():
            return HTMLResponse(content="username / email already exists . . .", status_code=400)

        cursor.execute(
            "INSERT INTO users (username, email, password) VALUES (%s, %s, %s)",
            (username, email, hashed_password),
        )
        log_activity(cursor, username, "USER_REGISTERED", target=email, details="New account registered")
        conn.commit()
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.get("/login", response_class=HTMLResponse)
def login_page(request: Request):
    if "username" in request.session:
        return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)
    return render_template(request, "saas-login.html")


@router.post("/login")
async def login(request: Request):
    form = await request.form()
    username = form.get("username", "").strip()
    password = form.get("password", "")

    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cursor.fetchone()

        if user and check_password_hash(user["password"], password):
            request.session["username"] = user["username"]
            log_activity(cursor, user["username"], "USER_LOGIN", target="portal", details="Signed in to portal")
            conn.commit()
            return RedirectResponse(url="/dashboard", status_code=status.HTTP_303_SEE_OTHER)

        flash(request, "Invalid Credntials . . . ")
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    finally:
        cursor.close()
        conn.close()


@router.get("/logout")
def logout(request: Request):
    username = request.session.pop("username", None)
    if username:
        try:
            conn = get_db()
            cursor = conn.cursor()
            log_activity(cursor, username, "USER_LOGOUT", target="portal", details="Signed out of portal")
            conn.commit()
            cursor.close()
            conn.close()
        except Exception:
            pass
    return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
