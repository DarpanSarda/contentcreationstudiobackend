"""
Provider Priority Manager - Handles API provider priority and fallback logic
"""

import logging
from typing import Dict, List, Optional, Any
from utils.DbManager import DbManager

logger = logging.getLogger(__name__)


class ProviderPriorityManager:
    """
    Manages provider priorities and implements fallback logic.
    Supports LLM, search, image, and video providers.
    """
    
    # Provider category mapping
    PROVIDER_CATEGORIES = {
        # LLM providers
        'groq': 'llm',
        'openai': 'llm',
        'anthropic': 'llm',
        'deepseek': 'llm',
        'google': 'llm',
        
        # Search providers
        'brave': 'search',
        'tavily': 'search',
        'serper': 'search',
        
        # Image providers
        'stability': 'image',
        'google_image': 'image',
        'openai_image': 'image',
        'replicate': 'image',
        
        # Video providers
        'stability_video': 'video',
        'replicate_video': 'video'
    }
    
    # Default priorities
    DEFAULT_PRIORITIES = {
        'llm': {'groq': 1, 'openai': 2, 'anthropic': 3, 'deepseek': 4, 'google': 5},
        'search': {'brave': 1, 'tavily': 2, 'serper': 3},
        'image': {'stability': 1, 'google_image': 2, 'openai_image': 3, 'replicate': 4},
        'video': {'stability_video': 1, 'replicate_video': 2}
    }
    
    @staticmethod
    def get_provider_category(provider: str) -> Optional[str]:
        """Get category for a provider"""
        return ProviderPriorityManager.PROVIDER_CATEGORIES.get(provider)
    
    @staticmethod
    def get_providers_by_priority(
        user_id: int,
        category: str,
        include_keys: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Get providers sorted by priority for a category.
        
        Args:
            user_id: User ID
            category: Provider category (llm, search, image, video)
            include_keys: Whether to include decrypted API keys
        
        Returns:
            List of providers sorted by priority (lowest number = highest priority)
        """
        db = DbManager()
        
        # Determine which priority column to use
        priority_column = f"{category}_priority"
        
        query = f"""
            SELECT 
                key_name as provider,
                encrypted_key,
                {priority_column} as priority
            FROM user_api_keys
            WHERE user_id = %s 
            AND category = %s
            AND {priority_column} < 999
            ORDER BY {priority_column} ASC
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id, category))
                results = cursor.fetchall()
        
        providers = []
        for row in results:
            provider_data = {
                'provider': row['provider'],
                'priority': row['priority']
            }
            
            if include_keys:
                # TODO: Decrypt the key
                provider_data['api_key'] = row['encrypted_key']
            
            providers.append(provider_data)
        
        return providers
    
    @staticmethod
    def update_priorities(
        user_id: int,
        priorities: Dict[str, Dict[str, int]]
    ) -> bool:
        """
        Update provider priorities for a user.
        
        Args:
            user_id: User ID
            priorities: Dict like {'llm': {'groq': 1, 'openai': 2}, ...}
        
        Returns:
            bool: Success status
        """
        db = DbManager()
        
        try:
            with db.get_connection() as conn:
                with db.get_cursor(connection=conn) as cursor:
                    for category, provider_priorities in priorities.items():
                        priority_column = f"{category}_priority"
                        
                        for provider, priority in provider_priorities.items():
                            # Update priority for this provider
                            update_query = f"""
                                UPDATE user_api_keys
                                SET {priority_column} = %s,
                                    updated_at = NOW()
                                WHERE user_id = %s 
                                AND key_name = %s
                            """
                            cursor.execute(update_query, (priority, user_id, provider))
                    
                    conn.commit()
            
            logger.info(f"Updated priorities for user {user_id}")
            return True
        
        except Exception as e:
            logger.error(f"Error updating priorities: {e}")
            return False
    
    @staticmethod
    def get_all_priorities(user_id: int) -> Dict[str, Dict[str, int]]:
        """
        Get all priorities for a user.
        
        Returns:
            Dict like {'llm': {'groq': 1, 'openai': 2}, ...}
        """
        db = DbManager()
        
        query = """
            SELECT 
                key_name,
                category,
                llm_priority,
                search_priority,
                image_priority,
                video_priority
            FROM user_api_keys
            WHERE user_id = %s
        """
        
        with db.get_connection() as conn:
            with db.get_cursor(connection=conn) as cursor:
                cursor.execute(query, (user_id,))
                results = cursor.fetchall()
        
        priorities = {
            'llm': {},
            'search': {},
            'image': {},
            'video': {}
        }
        
        for row in results:
            category = row['category']
            provider = row['key_name']
            
            if category == 'llm':
                priorities['llm'][provider] = row['llm_priority']
            elif category == 'search':
                priorities['search'][provider] = row['search_priority']
            elif category == 'image':
                priorities['image'][provider] = row['image_priority']
            elif category == 'video':
                priorities['video'][provider] = row['video_priority']
        
        return priorities
    
    @staticmethod
    def get_fallback_chain(user_id: int, category: str) -> List[str]:
        """
        Get the fallback chain for a category.
        
        Returns:
            List of provider names in priority order
        """
        providers = ProviderPriorityManager.get_providers_by_priority(
            user_id, category, include_keys=False
        )
        return [p['provider'] for p in providers]
