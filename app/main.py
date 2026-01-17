from fastapi import FastAPI
from app.db import Base, engine
from app.routers import core, dashboard, ai  # <-- add ai
from app.routers import core, dashboard, ai, admin
from app.routers import core, dashboard, ai, admin, voip

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Backend Core")

app.include_router(core.router)
app.include_router(dashboard.router)
app.include_router(ai.router)  # <-- register AI router
app.include_router(admin.router)
app.include_router(voip.router)
