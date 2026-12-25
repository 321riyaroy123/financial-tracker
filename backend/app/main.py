import os

from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.session import get_db

from app.models import User, Account, Transaction

from app.api.auth import router as auth_router
from app.api.accounts import router as accounts_router
from app.api.transactions import router as transactions_router
from app.api.budgets import router as budgets_router
from app.api.recurring_payments import router as recurring_payments_router
from app.api.dashboard import router as dashboard_router

app = FastAPI(
    title="Clover API",
    description="Personal Financial Management Platform",
    version="1.0.0"
)

def _get_cors_origins() -> list[str]:
    """Read allowed browser origins from the environment."""
    configured_origins = os.getenv("CORS_ORIGINS", "")
    origins = [
        origin.strip().rstrip("/")
        for origin in configured_origins.split(",")
        if origin.strip()
    ]
    if origins:
        return origins

    # Local development default. Production deployments must set CORS_ORIGINS.
    if os.getenv("APP_ENV", "development").lower() == "production":
        raise RuntimeError("CORS_ORIGINS must be configured in production")

    return ["http://localhost:5173", "http://127.0.0.1:5173"]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(accounts_router)
app.include_router(transactions_router)
app.include_router(budgets_router)
app.include_router(recurring_payments_router)
app.include_router(dashboard_router)

@app.get("/")
def root():
    return {"message": "Welcome to Clover API!"}


@app.get("/health/db", tags=["Health"])
def database_health(db: Session = Depends(get_db)):
    """Verify that the application can execute a query against PostgreSQL."""
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable",
        ) from exc

    return {"status": "ok", "database": "connected"}