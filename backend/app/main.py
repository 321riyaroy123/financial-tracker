from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.db.session import Base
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

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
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


@app.get("/health/db")
def database_health():
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))

    return {"database": "connected"}