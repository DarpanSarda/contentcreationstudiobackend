from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os
from routers import auth, content, agent, workflow, analytics, publishing, research, settings, support, user, websocket, billing, notifications, subscriptions, byok, usage
from utils.DbManager import DbManager
from services.SchedulerService import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan event handler for FastAPI application.
    Initializes database connection and scheduler on startup, closes on shutdown.
    """
    # Startup: Initialize database connection
    app.state.db = DbManager()
    print("Database connection pool initialized")

    # Startup: Start scheduled publishing service
    await start_scheduler()
    print("Scheduled publishing service started")

    yield

    # Shutdown: Stop scheduler
    await stop_scheduler()
    print("Scheduled publishing service stopped")

    # Shutdown: Close database connections
    app.state.db.close_all_connections()
    print("Database connections closed")


security = HTTPBearer()

app = FastAPI(
    lifespan=lifespan,
    title="Content Creation Studio API",
    description="API for content creation and management",
    version="1.0.0"
)


def get_db(request: Request) -> DbManager:
    """
    Dependency function to get database instance in routes.

    Usage in routes:
        @router.get("/users")
        async def get_users(db: DbManager = Depends(get_db)):
            users = db.execute_query("SELECT * FROM users")
            return users
    """
    return request.app.state.db


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(auth.auth_router, prefix="/auth", tags=["auth"])
app.include_router(content.content_router, prefix="/content", tags=["content"])
app.include_router(agent.agent_router, prefix="/agent", tags=["agent"])
app.include_router(workflow.workflow_router, prefix="/workflow", tags=["workflow"])
app.include_router(analytics.analytics_router, prefix="/analytics", tags=["analytics"])
app.include_router(publishing.publishing_router, prefix="/publishing", tags=["publishing"])
app.include_router(research.research_router, prefix="/research", tags=["research"])
app.include_router(settings.settings_router, prefix="/settings", tags=["settings"])
app.include_router(support.support_router, prefix="/support", tags=["support"])
app.include_router(user.user_management_router, prefix="/user", tags=["user"])
app.include_router(billing.billing_router, prefix="/billing", tags=["billing"])
app.include_router(notifications.notifications_router, prefix="/notifications", tags=["notifications"])
app.include_router(subscriptions.subscriptions_router, prefix="/subscriptions", tags=["subscriptions"])
app.include_router(byok.byok_router, prefix="/byok", tags=["byok"])
app.include_router(usage.usage_router, prefix="/usage", tags=["usage"])
app.include_router(websocket.router)  # WebSocket routes (no prefix needed)

# Mount static files for generated images
image_storage_path = Path(os.getenv("IMAGE_STORAGE_PATH", "./generated_images"))
image_storage_path.mkdir(parents=True, exist_ok=True)
app.mount("/images", StaticFiles(directory=str(image_storage_path)), name="images")


@app.get("/")
async def read_root():
    return {"message": "Welcome to the Content creation API"}