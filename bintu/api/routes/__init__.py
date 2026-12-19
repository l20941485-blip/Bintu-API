"""Aggregated HTTP routes for the Bintu API."""

from fastapi import APIRouter

from bintu.api.discovery import router as discovery_router
from bintu.api.routes.chunk import router as chunk_router
from bintu.api.routes.documents import router as documents_router
from bintu.api.routes.extract import router as extract_router
from bintu.api.routes.health import router as health_router
from bintu.api.routes.rag import router as rag_router

router = APIRouter()
router.include_router(discovery_router)
router.include_router(health_router)
router.include_router(extract_router)
router.include_router(chunk_router)
router.include_router(rag_router)
router.include_router(documents_router)

__all__ = ["router"]
