"""FastAPI entry point for the quant trading REST API."""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.db import close_conn
from api.routers import account, market, positions, risk, signals, trades


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    close_conn()


app = FastAPI(
    title="量化交易系统 API",
    description="为 Vue 前端提供账户、持仓、交易、信号、风控和行情数据。",
    version="1.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(account.router, prefix="/api/account", tags=["account"])
app.include_router(positions.router, prefix="/api/positions", tags=["positions"])
app.include_router(trades.router, prefix="/api/trades", tags=["trades"])
app.include_router(signals.router, prefix="/api/signals", tags=["signals"])
app.include_router(risk.router, prefix="/api/risk", tags=["risk"])
app.include_router(market.router, prefix="/api/market", tags=["market"])


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "service": "quant-api"}
