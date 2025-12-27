"""
Encryption utility for secure API key storage using Fernet symmetric encryption
"""

import os
import logging
from cryptography.fernet import Fernet
from typing import Optional

logger = logging.getLogger(__name__)


class Encryption:
    """Handles encryption and decryption of sensitive data"""
    
    def __init__(self):
        """Initialize encryption with key from environment"""
        encryption_key = os.getenv('ENCRYPTION_KEY')
        
        if not encryption_key:
            logger.warning("ENCRYPTION_KEY not found in environment. Generating temporary key.")
            logger.warning("⚠️  Add ENCRYPTION_KEY to .env for production use!")
            # Generate a temporary key (for development only)
            encryption_key = Fernet.generate_key().decode()
            logger.info(f"Temporary encryption key: {encryption_key}")
        
        try:
            # Ensure key is bytes
            if isinstance(encryption_key, str):
                encryption_key = encryption_key.encode()
            
            self.cipher = Fernet(encryption_key)
            logger.debug("Encryption initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize encryption: {e}")
            raise ValueError("Invalid encryption key. Please check ENCRYPTION_KEY in .env")
    
    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt plaintext string.
        
        Args:
            plaintext: String to encrypt
            
        Returns:
            Encrypted string (base64 encoded)
        """
        try:
            if not plaintext:
                return ""
            
            # Convert to bytes and encrypt
            plaintext_bytes = plaintext.encode()
            encrypted_bytes = self.cipher.encrypt(plaintext_bytes)
            
            # Return as string
            return encrypted_bytes.decode()
        except Exception as e:
            logger.error(f"Encryption error: {e}")
            raise
    
    def decrypt(self, encrypted_text: str) -> str:
        """
        Decrypt encrypted string.
        
        Args:
            encrypted_text: Encrypted string (base64 encoded)
            
        Returns:
            Decrypted plaintext string
        """
        try:
            if not encrypted_text:
                return ""
            
            # Convert to bytes and decrypt
            encrypted_bytes = encrypted_text.encode()
            decrypted_bytes = self.cipher.decrypt(encrypted_bytes)
            
            # Return as string
            return decrypted_bytes.decode()
        except Exception as e:
            logger.error(f"Decryption error: {e}")
            raise
    
    def mask_key(self, key: str, visible_chars: int = 4) -> str:
        """
        Mask an API key for display.
        
        Args:
            key: API key to mask
            visible_chars: Number of characters to show at end
            
        Returns:
            Masked key (e.g., "sk-...abc123")
        """
        if not key or len(key) <= visible_chars:
            return "***"
        
        prefix = key.split('-')[0] if '-' in key else key[:3]
        suffix = key[-visible_chars:]
        
        return f"{prefix}-...{suffix}"
    
    @staticmethod
    def generate_key() -> str:
        """
        Generate a new Fernet encryption key.
        
        Returns:
            Base64 encoded encryption key
        """
        return Fernet.generate_key().decode()
