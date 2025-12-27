# services/platforms/wordpress_client.py

import requests
import logging
from typing import Dict, Any, Optional
import base64

logger = logging.getLogger(__name__)


class WordPressClient:
    """
    WordPress REST API client for publishing content
    """
    
    def __init__(self, site_url: str, username: str, app_password: str):
        """
        Initialize WordPress client.
        
        Args:
            site_url: WordPress site URL (e.g., https://myblog.com or http://localhost/wordpress)
            username: WordPress username
            app_password: Application password OR regular WordPress password (if using Basic Auth plugin)
        """
        self.site_url = site_url.rstrip('/')
        self.username = username
        self.app_password = app_password
        self.api_base = f"{self.site_url}/wp-json/wp/v2"
        
        # Setup auth (works for both Application Passwords and Basic Auth)
        self.auth = (username, app_password)
        
        logger.info(f"WordPress client initialized for: {site_url}")
    
    def create_post(
        self,
        title: str,
        content: str,
        status: str = "draft",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Create a new WordPress post.
        
        Args:
            title: Post title
            content: Post content (HTML format)
            status: Post status ('draft', 'publish', 'pending')
            **kwargs: Additional parameters (categories, tags, featured_media, etc.)
            
        Returns:
            dict: Created post data
        """
        try:
            logger.info(f"Creating WordPress post: {title[:50]}...")
            
            # Prepare post data
            post_data = {
                "title": title,
                "content": content,
                "status": status
            }
            
            # Add optional parameters
            if kwargs.get("excerpt"):
                post_data["excerpt"] = kwargs["excerpt"]
            
            if kwargs.get("categories"):
                post_data["categories"] = kwargs["categories"]
            
            if kwargs.get("tags"):
                post_data["tags"] = kwargs["tags"]
            
            if kwargs.get("featured_media"):
                post_data["featured_media"] = kwargs["featured_media"]
            
            # Make API request
            response = requests.post(
                f"{self.api_base}/posts",
                json=post_data,
                auth=self.auth,
                headers={"Content-Type": "application/json"}
            )
            
            response.raise_for_status()
            
            result = response.json()
            
            logger.info(f"WordPress post created successfully. ID: {result.get('id')}")
            
            return {
                "success": True,
                "post_id": result.get("id"),
                "url": result.get("link"),
                "status": result.get("status"),
                "title": result.get("title", {}).get("rendered"),
                "data": result
            }
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"HTTP error creating WordPress post: {e}")
            logger.error(f"Response: {e.response.text if e.response else 'No response'}")
            return {
                "success": False,
                "error": "HTTP_ERROR",
                "message": str(e),
                "details": e.response.text if e.response else None
            }
        
        except Exception as e:
            logger.error(f"Error creating WordPress post: {e}")
            return {
                "success": False,
                "error": "CREATION_ERROR",
                "message": str(e)
            }
    
    def upload_media(self, image_path: str, title: str = None) -> Dict[str, Any]:
        """
        Upload media (image) to WordPress.
        
        Args:
            image_path: Path to image file
            title: Optional media title
            
        Returns:
            dict: Upload result with media ID
        """
        try:
            logger.info(f"Uploading media to WordPress: {image_path}")
            
            # Read image file
            with open(image_path, 'rb') as f:
                image_data = f.read()
            
            # Get filename
            import os
            filename = os.path.basename(image_path)
            
            # Determine content type
            if image_path.endswith('.png'):
                content_type = 'image/png'
            elif image_path.endswith('.jpg') or image_path.endswith('.jpeg'):
                content_type = 'image/jpeg'
            elif image_path.endswith('.gif'):
                content_type = 'image/gif'
            else:
                content_type = 'application/octet-stream'
            
            # Upload
            response = requests.post(
                f"{self.api_base}/media",
                headers={
                    "Content-Type": content_type,
                    "Content-Disposition": f"attachment; filename={filename}"
                },
                data=image_data,
                auth=self.auth
            )
            
            response.raise_for_status()
            
            result = response.json()
            
            logger.info(f"Media uploaded successfully. ID: {result.get('id')}")
            
            return {
                "success": True,
                "media_id": result.get("id"),
                "url": result.get("source_url"),
                "data": result
            }
            
        except Exception as e:
            logger.error(f"Error uploading media: {e}")
            return {
                "success": False,
                "error": "UPLOAD_ERROR",
                "message": str(e)
            }
    
    def update_post(self, post_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Update existing post.
        
        Args:
            post_id: WordPress post ID
            updates: Dictionary of fields to update
            
        Returns:
            dict: Update result
        """
        try:
            logger.info(f"Updating WordPress post ID: {post_id}")
            
            response = requests.post(
                f"{self.api_base}/posts/{post_id}",
                json=updates,
                auth=self.auth
            )
            
            response.raise_for_status()
            
            result = response.json()
            
            logger.info(f"Post {post_id} updated successfully")
            
            return {
                "success": True,
                "post_id": result.get("id"),
                "url": result.get("link"),
                "data": result
            }
            
        except Exception as e:
            logger.error(f"Error updating post: {e}")
            return {
                "success": False,
                "error": "UPDATE_ERROR",
                "message": str(e)
            }
    
    def delete_post(self, post_id: int) -> Dict[str, Any]:
        """
        Delete post.
        
        Args:
            post_id: WordPress post ID
            
        Returns:
            dict: Deletion result
        """
        try:
            logger.info(f"Deleting WordPress post ID: {post_id}")
            
            response = requests.delete(
                f"{self.api_base}/posts/{post_id}",
                auth=self.auth
            )
            
            response.raise_for_status()
            
            logger.info(f"Post {post_id} deleted successfully")
            
            return {
                "success": True,
                "message": "Post deleted successfully"
            }
            
        except Exception as e:
            logger.error(f"Error deleting post: {e}")
            return {
                "success": False,
                "error": "DELETE_ERROR",
                "message": str(e)
            }
    
    def get_categories(self) -> Dict[str, Any]:
        """
        Get all categories.
        
        Returns:
            dict: List of categories
        """
        try:
            response = requests.get(
                f"{self.api_base}/categories",
                auth=self.auth
            )
            
            response.raise_for_status()
            
            categories = response.json()
            
            return {
                "success": True,
                "categories": categories
            }
            
        except Exception as e:
            logger.error(f"Error getting categories: {e}")
            return {
                "success": False,
                "error": "FETCH_ERROR",
                "message": str(e)
            }
    
    def create_category(self, name: str, description: str = "") -> Dict[str, Any]:
        """
        Create new category.
        
        Args:
            name: Category name
            description: Category description
            
        Returns:
            dict: Created category
        """
        try:
            response = requests.post(
                f"{self.api_base}/categories",
                json={
                    "name": name,
                    "description": description
                },
                auth=self.auth
            )
            
            response.raise_for_status()
            
            result = response.json()
            
            return {
                "success": True,
                "category_id": result.get("id"),
                "name": result.get("name"),
                "data": result
            }
            
        except Exception as e:
            logger.error(f"Error creating category: {e}")
            return {
                "success": False,
                "error": "CREATION_ERROR",
                "message": str(e)
            }
    
    def test_connection(self) -> Dict[str, Any]:
        """
        Test WordPress connection.
        
        Returns:
            dict: Connection test result with success status and details
        """
        try:
            response = requests.get(
                f"{self.api_base}/posts",
                auth=self.auth,
                params={"per_page": 1}
            )
            
            response.raise_for_status()
            
            logger.info("WordPress connection test successful")
            
            # Get site info for additional details
            try:
                site_response = requests.get(
                    f"{self.site_url}/wp-json",
                    auth=self.auth
                )
                site_info = site_response.json() if site_response.ok else {}
            except:
                site_info = {}
            
            return {
                "success": True,
                "message": "Connection successful",
                "details": {
                    "site_url": self.site_url,
                    "site_name": site_info.get("name", ""),
                    "description": site_info.get("description", ""),
                    "authentication": "verified"
                }
            }
            
        except requests.exceptions.HTTPError as e:
            logger.error(f"WordPress connection test failed: {e}")
            error_detail = ""
            if e.response:
                try:
                    error_data = e.response.json()
                    error_detail = error_data.get("message", e.response.text)
                except:
                    error_detail = e.response.text
            
            return {
                "success": False,
                "message": f"Connection failed: {str(e)}",
                "details": {
                    "error": error_detail,
                    "status_code": e.response.status_code if e.response else None
                }
            }
        
        except Exception as e:
            logger.error(f"WordPress connection test failed: {e}")
            return {
                "success": False,
                "message": f"Connection failed: {str(e)}",
                "details": {}
            }