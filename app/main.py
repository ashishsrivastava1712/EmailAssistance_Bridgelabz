from fastapi import FastAPI
from api.routes import router

app = FastAPI(title="AI Customer Email Assistant", version="0.1.0")
app.include_router(router)
