"""
API Keys Service - Manages encrypted user API keys
"""

from typing import Dict, Optional, Any
import logging
from utils.DbManager import DbManager
from utils.Encryption import Encryption

logger = logging.getLogger(__name__)


class ApiKeysService:
    """Service for managing encrypted API keys"""
    
    def __init__(self):
        self.db = DbManager()
        self.encryption = Encryption()
    
    def get_api_keys(self, user_id: int, masked: bool = True) -> Dict[str, str]:
        """
        Get user's API keys.
        
        Args:
            user_id: User ID
            masked: If True, return masked keys for display
            
        Returns:
            Dictionary of key_name: key_value (masked or decrypted)
        """
        try:
            query = """
                SELECT key_name, encrypted_key
                FROM user_api_keys
                WHERE user_id = %s
            """
            
            results = self.db.execute_query(query, (user_id,), dict_cursor=True)
            
            keys = {}
            if results:
                for row in results:
                    key_name = row.get('key_name')
                    encrypted_key = row.get('encrypted_key')
                    
                    if masked:
                        # Decrypt and mask
                        decrypted = self.encryption.decrypt(encrypted_key)
                        keys[key_name] = self.encryption.mask_key(decrypted)
                    else:
                        # Decrypt fully (for internal use only)
                        keys[key_name] = self.encryption.decrypt(encrypted_key)
            
            return keys
        
        except Exception as e:
            logger.error(f"Error getting API keys: {e}")
            raise
    
    def update_api_key(
        self,
        user_id: int,
        key_name: str,
        key_value: str
    ) -> Dict[str, Any]:
        """
        Update or insert an API key.
        
        Args:
            user_id: User ID
            key_name: Name of the key (e.g., 'openai', 'brave_search')
            key_value: The actual API key value
            
        Returns:
            Success status and message
        """
        try:
            # Validate key_name
            valid_key_names = [
                'openai', 'brave_search', 'dalle', 'groq',
                'anthropic', 'google', 'stability_ai'
            ]
            
            if key_name not in valid_key_names:
                return {
                    "success": False,
                    "error": "INVALID_KEY_NAME",
                    "message": f"Invalid key name. Must be one of: {', '.join(valid_key_names)}"
                }
            
            # Encrypt the key
            encrypted_key = self.encryption.encrypt(key_value)
            
            # Check if key exists
            existing = self.db.execute_query(
                "SELECT id FROM user_api_keys WHERE user_id = %s AND key_name = %s",
                (user_id, key_name),
                dict_cursor=True
            )
            
            if existing and len(existing) > 0:
                # Update existing
                query = """
                    UPDATE user_api_keys
                    SET encrypted_key = %s,
                        updated_at = NOW()
                    WHERE user_id = %s AND key_name = %s
                """
                self.db.execute_update(query, (encrypted_key, user_id, key_name))
            else:
                # Insert new
                query = """
                    INSERT INTO user_api_keys (user_id, key_name, encrypted_key)
                    VALUES (%s, %s, %s)
                """
                self.db.execute_update(query, (user_id, key_name, encrypted_key))
            
            logger.info(f"API key '{key_name}' updated for user {user_id}")
            
            return {
                "success": True,
                "message": f"API key '{key_name}' updated successfully"
            }
        
        except Exception as e:
            logger.error(f"Error updating API key: {e}")
            raise
    
    def delete_api_key(self, user_id: int, key_name: str) -> Dict[str, Any]:
        """
        Delete an API key.
        
        Args:
            user_id: User ID
            key_name: Name of the key to delete
            
        Returns:
            Success status and message
        """
        try:
            query = """
                DELETE FROM user_api_keys
                WHERE user_id = %s AND key_name = %s
            """
            
            self.db.execute_update(query, (user_id, key_name))
            
            logger.info(f"API key '{key_name}' deleted for user {user_id}")
            
            return {
                "success": True,
                "message": f"API key '{key_name}' deleted successfully"
            }
        
        except Exception as e:
            logger.error(f"Error deleting API key: {e}")
            raise
    
    def get_decrypted_key(self, user_id: int, key_name: str) -> Optional[str]:
        """
        Get a specific decrypted API key for internal use.
        
        Args:
            user_id: User ID
            key_name: Name of the key
            
        Returns:
            Decrypted key value or None
        """
        try:
            query = """
                SELECT encrypted_key
                FROM user_api_keys
                WHERE user_id = %s AND key_name = %s
            """
            
            result = self.db.execute_query(query, (user_id, key_name), dict_cursor=True)
            
            if result and len(result) > 0:
                encrypted_key = result[0].get('encrypted_key')
                return self.encryption.decrypt(encrypted_key)
            
            return None
        
        except Exception as e:
            logger.error(f"Error getting decrypted key: {e}")
            return None
