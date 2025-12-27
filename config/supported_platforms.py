"""
Supported Platforms Configuration
Defines all platforms supported by the content creation studio
"""

SUPPORTED_PLATFORMS = [
    {
        "id": "wordpress",
        "name": "WordPress",
        "description": "Publish to WordPress blogs and websites",
        "icon": "wordpress",
        "requires": ["site_url", "username", "api_key"],
        "optional": ["default_category", "default_tags"],
        "features": ["auto_publish", "schedule", "categories", "tags", "featured_image"],
        "documentation_url": "https://developer.wordpress.org/rest-api/",
        "status": "active"
    },
    {
        "id": "medium",
        "name": "Medium",
        "description": "Publish articles on Medium",
        "icon": "medium",
        "requires": ["api_token"],
        "optional": ["publication_id"],
        "features": ["auto_publish", "schedule", "tags", "canonical_url"],
        "documentation_url": "https://github.com/Medium/medium-api-docs",
        "status": "beta"
    },
    {
        "id": "linkedin",
        "name": "LinkedIn",
        "description": "Share posts on LinkedIn",
        "icon": "linkedin",
        "requires": ["oauth_token"],
        "optional": ["organization_id"],
        "features": ["auto_publish", "schedule", "mentions"],
        "documentation_url": "https://docs.microsoft.com/en-us/linkedin/",
        "status": "active"
    },
    {
        "id": "twitter",
        "name": "Twitter/X",
        "description": "Post tweets and threads",
        "icon": "twitter",
        "requires": ["api_key", "api_secret", "access_token", "access_secret"],
        "optional": [],
        "features": ["auto_publish", "schedule", "threads", "media"],
        "documentation_url": "https://developer.twitter.com/en/docs",
        "status": "beta"
    },
    {
        "id": "facebook",
        "name": "Facebook",
        "description": "Post to Facebook pages",
        "icon": "facebook",
        "requires": ["oauth_token", "page_id"],
        "optional": [],
        "features": ["auto_publish", "schedule", "media"],
        "documentation_url": "https://developers.facebook.com/docs/",
        "status": "beta"
    },
    {
        "id": "devto",
        "name": "Dev.to",
        "description": "Publish articles on Dev.to",
        "icon": "devto",
        "requires": ["api_key"],
        "optional": ["organization_id"],
        "features": ["auto_publish", "schedule", "tags", "series"],
        "documentation_url": "https://developers.forem.com/api/",
        "status": "active"
    }
]

def get_supported_platforms():
    """Get list of all supported platforms"""
    return SUPPORTED_PLATFORMS

def get_platform_by_id(platform_id: str):
    """Get specific platform by ID"""
    for platform in SUPPORTED_PLATFORMS:
        if platform["id"] == platform_id:
            return platform
    return None

def get_active_platforms():
    """Get only active platforms"""
    return [p for p in SUPPORTED_PLATFORMS if p.get("status") == "active"]
