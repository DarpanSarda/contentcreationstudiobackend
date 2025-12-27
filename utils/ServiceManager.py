"""
Service Manager - Singleton pattern for shared services
Ensures only one instance of each service is created
"""

import logging
from typing import Optional
from utils.DbManager import DbManager
from utils.RedisManager import RedisManager
# QdrantManager kept in utils/ for future use, but not initialized in ServiceManager
from services.LLMService import LLMService
from services.EmbeddingService import EmbeddingService
from services.SearchService import SearchManager
from services.ContentService import ContentService
from services.AnalyticsService import AnalyticsService
from services.GoogleImageService import GoogleImageService

logger = logging.getLogger(__name__)


class ServiceManager:
    """
    Singleton service manager to prevent duplicate service initialization.
    All services are created once and reused across the application.
    """
    
    _instance: Optional['ServiceManager'] = None
    _initialized: bool = False
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize all services once"""
        if self._initialized:
            return
        
        logger.info("Initializing ServiceManager (singleton)...")
        
        # Core infrastructure
        self._db_manager = None
        self._redis_manager = None
        # Qdrant removed - not currently used
        
        # AI services
        self._llm_service = None
        self._embedding_service = None
        self._search_service = None
        self._image_service = None
        
        # Business services
        self._content_service = None
        self._analytics_service = None
        
        self._initialized = True
        logger.info("ServiceManager initialized")
    
    @property
    def db(self) -> DbManager:
        """Get database manager (singleton)"""
        if self._db_manager is None:
            self._db_manager = DbManager()
            logger.info("✓ DbManager initialized (shared instance)")
        return self._db_manager
    
    @property
    def redis(self) -> RedisManager:
        """Get Redis manager (singleton)"""
        if self._redis_manager is None:
            self._redis_manager = RedisManager()
            logger.info("✓ RedisManager initialized (shared instance)")
        return self._redis_manager
    

    
    @property
    def llm(self) -> LLMService:
        """Get LLM service (singleton)"""
        if self._llm_service is None:
            self._llm_service = LLMService()
            logger.info("✓ LLMService initialized (shared instance)")
        return self._llm_service
    
    @property
    def embedding(self) -> EmbeddingService:
        """Get embedding service (singleton)"""
        if self._embedding_service is None:
            self._embedding_service = EmbeddingService()
            logger.info("✓ EmbeddingService initialized (shared instance)")
        return self._embedding_service
    
    @property
    def search(self) -> SearchManager:
        """Get search service (singleton)"""
        if self._search_service is None:
            self._search_service = SearchManager()
            logger.info("✓ SearchManager initialized (shared instance)")
        return self._search_service
    
    @property
    def image(self) -> GoogleImageService:
        """Get image generation service (singleton)"""
        if self._image_service is None:
            try:
                self._image_service = GoogleImageService()
                logger.info("✓ GoogleImageService initialized (shared instance)")
            except Exception as e:
                logger.warning(f"GoogleImageService initialization failed: {e}")
                self._image_service = None
        return self._image_service
    
    @property
    def content(self) -> ContentService:
        """Get content service (singleton)"""
        if self._content_service is None:
            self._content_service = ContentService()
            logger.info("✓ ContentService initialized (shared instance)")
        return self._content_service
    
    @property
    def analytics(self) -> AnalyticsService:
        """Get analytics service (singleton)"""
        if self._analytics_service is None:
            self._analytics_service = AnalyticsService()
            logger.info("✓ AnalyticsService initialized (shared instance)")
        return self._analytics_service
    
    def cleanup(self):
        """Cleanup all services"""
        logger.info("Cleaning up ServiceManager...")
        
        if self._db_manager:
            self._db_manager.close_all()
        
        if self._redis_manager:
            self._redis_manager.close()
        
        logger.info("ServiceManager cleanup complete")


# Global singleton instance
_service_manager = ServiceManager()


def get_services() -> ServiceManager:
    """
    Get the global service manager instance.
    
    Usage:
        services = get_services()
        db = services.db
        redis = services.redis
    """
    return _service_manager
