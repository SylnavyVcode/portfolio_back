import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.core.config import get_settings
from app.core.rate_limit import limiter
from app.routers import activities, admin, auth, blog, cart, courses, enrollments, payments, social

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

settings = get_settings()

app = FastAPI(
    title="Portfolio Valmy — API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Gestion d'erreurs centralisée : jamais de stack trace côté client.
    logger.exception("Erreur non gérée sur %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Erreur interne du serveur"})


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}


# Racine et favicon : évite les 404 dans les logs quand l'URL du
# déploiement est ouverte dans un navigateur.
@app.get("/", include_in_schema=False)
def root():
    return {"service": "Portfolio Valmy — API", "docs": "/api/docs", "health": "/api/health"}


@app.get("/favicon.ico", include_in_schema=False)
@app.get("/favicon.png", include_in_schema=False)
def favicon():
    return Response(status_code=204)


app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(blog.router, prefix="/api/blog", tags=["blog"])
app.include_router(courses.router, prefix="/api/courses", tags=["courses"])
app.include_router(cart.router, prefix="/api/cart", tags=["cart"])
app.include_router(enrollments.router, prefix="/api/me", tags=["me"])
app.include_router(payments.router, prefix="/api/payments", tags=["payments"])
app.include_router(social.router, prefix="/api", tags=["social"])
app.include_router(activities.router, prefix="/api/activities", tags=["activities"])
app.include_router(activities.admin_router, prefix="/api/admin/activities", tags=["admin"])
app.include_router(admin.router, prefix="/api/admin", tags=["admin"])
