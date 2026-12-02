import json
import os
import urllib.parse
from typing import Optional
from markupsafe import Markup

from fastapi import FastAPI, Request, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from config import BASE_DIR, DEFAULT_SETTINGS


class ArgsAdapter:
    """Compatibility adapter allowing Jinja templates to access request.args like Flask."""

    def __init__(self, query_params):
        self._params = query_params

    def get(self, key, default=""):
        val = self._params.get(key)
        return val if val is not None else default

    def to_dict(self, flat=True):
        return dict(self._params)

    def __getitem__(self, key):
        return self._params[key]

    def __contains__(self, key):
        return key in self._params


@property
def _request_args_prop(self: Request):
    if not hasattr(self, "_cached_args"):
        self._cached_args = ArgsAdapter(self.query_params)
    return self._cached_args


Request.args = _request_args_prop


def flash(request: Request, message: str, category: str = "message") -> None:
    """Queue a one-time flash message in the user's session."""
    if "_flashes" not in request.session:
        request.session["_flashes"] = []
    request.session["_flashes"].append(message)


def get_flashed_messages_helper(request: Request):
    """Return a zero-arg callable matching Flask's get_flashed_messages()."""
    def _getter():
        return request.session.pop("_flashes", [])
    return _getter


templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))
templates.env.add_extension("jinja2.ext.do")
templates.env.filters["urlencode"] = lambda d: urllib.parse.urlencode(d)
templates.env.filters["tojson"] = lambda obj: Markup(json.dumps(obj, default=str))


def _default_url_for(name: str, **kwargs) -> str:
    if name == "static":
        path = kwargs.get("path") or kwargs.get("filename", "")
        return f"/static/{path}"
    return f"/{name.lstrip('/')}"


templates.env.globals["url_for"] = _default_url_for


def register_url_for(app_instance: FastAPI) -> None:
    """Bind FastAPI route resolution to Jinja's url_for global."""
    def custom_url_for(name: str, **kwargs):
        if name == "static" and "filename" in kwargs:
            kwargs["path"] = kwargs.pop("filename")
        try:
            return app_instance.url_path_for(name, **kwargs)
        except Exception:
            if name == "static":
                return f"/static/{kwargs.get('path', '')}"
            return f"/{name.lstrip('/')}"

    templates.env.globals["url_for"] = custom_url_for


def render_template(request: Request, template_name: str, context: Optional[dict] = None, status_code: int = 200):
    """Render a Jinja template with flash messages and active navigation context."""
    ctx = {
        "get_flashed_messages": get_flashed_messages_helper(request),
        "current_path": request.url.path,
        "current_user": request.session.get("username") if hasattr(request, "session") else None,
        "brand_name": DEFAULT_SETTINGS["company_name"],
    }
    if context:
        ctx.update(context)
    try:
        return templates.TemplateResponse(
            request=request,
            name=template_name,
            context=ctx,
            status_code=status_code,
        )
    except TypeError:
        ctx["request"] = request
        return templates.TemplateResponse(template_name, ctx, status_code=status_code)


def require_admin(request: Request) -> Optional[RedirectResponse]:
    """Return a redirect to /login if the session does not belong to an admin."""
    if "username" not in request.session or request.session["username"] != "admin":
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    return None
