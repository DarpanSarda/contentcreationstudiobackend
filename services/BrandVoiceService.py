"""
Brand Voice Service - Manages user brand voice settings
"""

from typing import Dict, Optional, Any, List
import logging
from utils.DbManager import DbManager
import json

logger = logging.getLogger(__name__)


class BrandVoiceService:
    """Service for managing brand voice settings"""
    
    def __init__(self):
        self.db = DbManager()
    
    def get_brand_voice(self, user_id: int) -> Dict[str, Any]:
        """
        Get user's brand voice settings.
        
        Args:
            user_id: User ID
            
        Returns:
            Brand voice settings or defaults
        """
        try:
            query = """
                SELECT 
                    brand_guidelines,
                    tone_descriptors,
                    do_list,
                    dont_list
                FROM brand_voice
                WHERE user_id = %s
            """
            
            result = self.db.execute_query(query, (user_id,), dict_cursor=True)
            
            if result and len(result) > 0:
                row = result[0]
                return {
                    "brand_guidelines": row.get('brand_guidelines', ''),
                    "tone_descriptors": row.get('tone_descriptors', []),
                    "do": row.get('do_list', []),
                    "dont": row.get('dont_list', [])
                }
            else:
                # Return defaults for new users
                return self._get_default_brand_voice()
        
        except Exception as e:
            logger.error(f"Error getting brand voice: {e}")
            raise
    
    def update_brand_voice(
        self,
        user_id: int,
        brand_guidelines: Optional[str] = None,
        tone_descriptors: Optional[List[str]] = None,
        do_list: Optional[List[str]] = None,
        dont_list: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """
        Update user's brand voice settings.
        
        Args:
            user_id: User ID
            brand_guidelines: Brand guidelines text
            tone_descriptors: List of tone descriptors
            do_list: List of do's
            dont_list: List of don'ts
            
        Returns:
            Success status and message
        """
        try:
            # Check if brand voice exists
            existing = self.db.execute_query(
                "SELECT id FROM brand_voice WHERE user_id = %s",
                (user_id,),
                dict_cursor=True
            )
            
            if existing and len(existing) > 0:
                # Update existing
                query = """
                    UPDATE brand_voice
                    SET brand_guidelines = COALESCE(%s, brand_guidelines),
                        tone_descriptors = COALESCE(%s, tone_descriptors),
                        do_list = COALESCE(%s, do_list),
                        dont_list = COALESCE(%s, dont_list),
                        updated_at = NOW()
                    WHERE user_id = %s
                """
                
                self.db.execute_update(
                    query,
                    (
                        brand_guidelines,
                        json.dumps(tone_descriptors) if tone_descriptors is not None else None,
                        json.dumps(do_list) if do_list is not None else None,
                        json.dumps(dont_list) if dont_list is not None else None,
                        user_id
                    )
                )
            else:
                # Insert new
                query = """
                    INSERT INTO brand_voice 
                    (user_id, brand_guidelines, tone_descriptors, do_list, dont_list)
                    VALUES (%s, %s, %s, %s, %s)
                """
                
                self.db.execute_update(
                    query,
                    (
                        user_id,
                        brand_guidelines or '',
                        json.dumps(tone_descriptors or []),
                        json.dumps(do_list or []),
                        json.dumps(dont_list or [])
                    )
                )
            
            logger.info(f"Brand voice updated for user {user_id}")
            
            return {
                "success": True,
                "message": "Brand voice updated successfully"
            }
        
        except Exception as e:
            logger.error(f"Error updating brand voice: {e}")
            raise
    
    def _get_default_brand_voice(self) -> Dict[str, Any]:
        """Get default brand voice for new users"""
        return {
            "brand_guidelines": "",
            "tone_descriptors": [],
            "do": [],
            "dont": []
        }
    
    def get_brand_voice_for_prompt(self, user_id: int) -> str:
        """
        Get brand voice formatted for LLM prompts.
        
        Args:
            user_id: User ID
            
        Returns:
            Formatted brand voice text for prompts
        """
        try:
            brand_voice = self.get_brand_voice(user_id)
            
            if not any([
                brand_voice.get('brand_guidelines'),
                brand_voice.get('tone_descriptors'),
                brand_voice.get('do'),
                brand_voice.get('dont')
            ]):
                return ""
            
            prompt_parts = []
            
            if brand_voice.get('brand_guidelines'):
                prompt_parts.append(f"Brand Guidelines: {brand_voice['brand_guidelines']}")
            
            if brand_voice.get('tone_descriptors'):
                tones = ', '.join(brand_voice['tone_descriptors'])
                prompt_parts.append(f"Tone: {tones}")
            
            if brand_voice.get('do'):
                dos = '\n- '.join(brand_voice['do'])
                prompt_parts.append(f"Do:\n- {dos}")
            
            if brand_voice.get('dont'):
                donts = '\n- '.join(brand_voice['dont'])
                prompt_parts.append(f"Don't:\n- {donts}")
            
            return '\n\n'.join(prompt_parts)
        
        except Exception as e:
            logger.error(f"Error formatting brand voice for prompt: {e}")
            return ""
