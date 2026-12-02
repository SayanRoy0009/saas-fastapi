import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.sessions import SessionMiddleware

from api import api_router
from config import APP_TITLE, BASE_DIR, SECRET_KEY
from database import get_db  # noqa: F401 (re-exported for compatibility)
from dependencies import register_url_for, render_template
from routers import (
    activity,
    auth,
    customers,
    dashboard,
    invoices,
    plans,
    settings,
    subscriptions,
)

app = FastAPI(title=APP_TITLE)
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.mount(
    "/static",
    StaticFiles(directory=os.path.join(BASE_DIR, "static")),
    name="static",
)
register_url_for(app)

app.include_router(api_router, prefix="/api")
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(plans.router)
app.include_router(customers.router)
app.include_router(subscriptions.router)
app.include_router(invoices.router)
app.include_router(activity.router)
app.include_router(settings.router)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
    if exc.status_code == 404:
        return render_template(
            request,
            "404.html",
            {"error_message": "The page you are looking for does not exist."},
            status_code=404,
        )
    return render_template(
        request,
        "500.html",
        {"error_message": str(exc.detail or "Unexpected error occurred.")},
        status_code=exc.status_code,
    )


@app.exception_handler(Exception)
async def internal_exception_handler(request: Request, exc: Exception):
    if request.url.path.startswith("/api"):
        return JSONResponse({"detail": "Internal server error"}, status_code=500)
    return render_template(
        request,
        "500.html",
        {"error_message": "Something went wrong on our end. Please try again."},
        status_code=500,
    )


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
