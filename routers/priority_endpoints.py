

# ============================================================================
# API PRIORITY ENDPOINTS
# ============================================================================

@settings_router.get("/api-key-priorities")
async def get_api_key_priorities(user_id: int = Depends(verify_token)):
    """
    Get API key priorities for all categories.
    
    Returns provider priorities for LLM, search, image, and video categories.
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        priorities = ProviderPriorityManager.get_all_priorities(user_id)
        
        return {
            "success": True,
            "priorities": priorities
        }
    
    except Exception as e:
        logger.error(f"Get priorities error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get API key priorities"
        )


@settings_router.put("/api-key-priorities")
async def update_api_key_priorities(
    priorities: Dict[str, Dict[str, int]],
    user_id: int = Depends(verify_token)
):
    """
    Update API key priorities.
    
    Request body:
    {
        "llm": {"groq": 1, "openai": 2, "anthropic": 3},
        "search": {"brave": 1, "tavily": 2},
        "image": {"stability": 1, "google": 2},
        "video": {"stability": 1, "replicate": 2}
    }
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        success = ProviderPriorityManager.update_priorities(user_id, priorities)
        
        if not success:
            raise HTTPException(
                status_code=500,
                detail="Failed to update priorities"
            )
        
        return {
            "success": True,
            "message": "Priorities updated successfully"
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Update priorities error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to update API key priorities"
        )


@settings_router.get("/provider-fallback-chain/{category}")
async def get_fallback_chain(
    category: str,
    user_id: int = Depends(verify_token)
):
    """
    Get the fallback chain for a specific category.
    
    Args:
        category: Provider category (llm, search, image, video)
    
    Returns:
        List of providers in priority order
    """
    try:
        from utils.ProviderPriorityManager import ProviderPriorityManager
        
        if category not in ['llm', 'search', 'image', 'video']:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid category: {category}"
            )
        
        chain = ProviderPriorityManager.get_fallback_chain(user_id, category)
        
        return {
            "success": True,
            "category": category,
            "fallback_chain": chain
        }
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Get fallback chain error: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to get fallback chain"
        )
