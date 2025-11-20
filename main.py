from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer
from routers import auth, content, agent, workflow, analytics, publishing, research, settings, support, user
from utils.DbManager import DbManager


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan event handler for FastAPI application.
    Initializes database connection on startup and closes on shutdown.
    """
    # Startup: Initialize database connection
    app.state.db = DbManager()
    print("Database connection pool initialized")

    yield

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


@app.get("/")
async def read_root():
    return {"message": "Welcome to the Content creation API"}