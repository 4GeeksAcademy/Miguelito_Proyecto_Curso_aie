"""HealthCore API: incident analysis and supplier directory."""

import logging

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import JSONResponse

from scripts.incident_analyzer.api import app, create_app

logger = logging.getLogger(__name__)

try:  # Package import from repository root.
	from .auth_dependencies import get_current_user
	from .routes.auth import router as auth_router
	from .routes.incidents import router as incidents_router
	from .routes.profiles import router as profiles_router
	from .routes.suppliers import router as suppliers_router
	from .routes.users import router as users_router
except ImportError:  # Direct `uvicorn main:app` from services/api.
	from auth_dependencies import get_current_user
	from routes.auth import router as auth_router
	from routes.incidents import router as incidents_router
	from routes.profiles import router as profiles_router
	from routes.suppliers import router as suppliers_router
	from routes.users import router as users_router

app.add_middleware(
	CORSMiddleware,
	allow_origins=["http://localhost:3000"],
	allow_origin_regex=r"https://.*\.app\.github\.dev",
	allow_credentials=True,
	allow_methods=["*"],
	allow_headers=["*"],
)


@app.middleware("http")
async def authenticate_incident_routes(request: Request, call_next):
	"""Pass a verified bearer principal to the incident analyzer routes."""
	path = request.url.path
	if path == "/api/incidents" or path.startswith("/api/incidents/"):
		authorization = request.headers.get("authorization", "")
		if not authorization.lower().startswith("bearer "):
			return JSONResponse(
				{"detail": "Could not validate credentials"},
				status_code=401,
				headers={"WWW-Authenticate": "Bearer"},
			)
		token = authorization.split(" ", maxsplit=1)[1].strip()
		try:
			user = get_current_user(token)
		except HTTPException:
			return JSONResponse(
				{"detail": "Could not validate credentials"},
				status_code=401,
				headers={"WWW-Authenticate": "Bearer"},
			)
		request.state.authenticated_user_id = str(user["id"])
		request.state.authenticated_role = str(user["role"])
	return await call_next(request)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
	"""Log safe error metadata while returning a generic response to clients."""
	logger.error(
		"Unhandled API error for %s %s (%s)",
		request.method,
		request.url.path,
		type(exc).__name__,
	)
	return JSONResponse(
		{"detail": "Error interno del servidor."},
		status_code=500,
	)


@app.exception_handler(RequestValidationError)
async def handle_incident_request_validation(request: Request, exc: RequestValidationError):
	"""Use the incident API's documented 400 field/message validation contract."""
	if request.url.path == "/api/incidents" or request.url.path.startswith("/api/incidents/"):
		errors = []
		for error in exc.errors():
			location = error.get("loc", ())
			field = location[-1] if location and isinstance(location[-1], str) else "body"
			error_type = error.get("type", "")
			if error_type == "missing":
				message = "Este campo es obligatorio."
			elif error_type == "extra_forbidden":
				message = "Este campo no está permitido."
			elif error_type == "enum":
				message = "El valor no pertenece a las opciones permitidas."
			elif error_type == "string_too_short":
				message = "El valor no puede estar vacío."
			elif error_type == "string_too_long":
				message = "El texto supera la longitud máxima permitida."
			elif error_type == "value_error":
				safe_message = {
					"category": "La categoría no pertenece al catálogo permitido.",
					"branch": "La sede debe ser 'central' o usar el prefijo US- o UK-.",
					"title": "El campo no puede estar vacío.",
					"description": "El campo no puede estar vacío.",
				}
				message = safe_message.get(str(field), "El valor no es válido.")
			else:
				message = "El valor no es válido."
			errors.append({"field": field, "message": message})
		return JSONResponse(
			{"detail": {"errors": errors}},
			status_code=400,
		)
	return JSONResponse({"detail": "Solicitud no válida."}, status_code=422)


app.include_router(suppliers_router)
app.include_router(incidents_router)
app.include_router(auth_router)
app.include_router(users_router)
app.include_router(profiles_router)


@app.get("/openapi.json", include_in_schema=False)
async def openapi_schema():
	"""Expose the combined API schema for Swagger UI."""
	return app.openapi()


@app.get("/docs", include_in_schema=False)
async def swagger_docs():
	"""Serve Swagger UI for the complete API, including OAuth2 authorization."""
	return get_swagger_ui_html(
		openapi_url="/openapi.json",
		title=f"{app.title} - Swagger UI",
		oauth2_redirect_url="/docs/oauth2-redirect",
	)


@app.get("/docs/oauth2-redirect", include_in_schema=False)
async def swagger_oauth2_redirect():
	"""Complete the Swagger UI OAuth2 authorization redirect flow."""
	return get_swagger_ui_oauth2_redirect_html()

__all__ = ["app", "create_app"]