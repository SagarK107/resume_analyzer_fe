from fastapi import FastAPI

from app.api import health

app = FastAPI(title="MatchLens API")
app.include_router(health.router)
