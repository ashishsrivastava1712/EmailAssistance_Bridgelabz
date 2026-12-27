from fastapi import FastAPI
from api.routes import router
from exceptions import register_exception_handlers

# FastAPI application entrypoint with email assistant routes and centralized exception handlers
app = FastAPI(title="AI Customer Email Assistant", version="0.1.0")
register_exception_handlers(app)
app.include_router(router)
