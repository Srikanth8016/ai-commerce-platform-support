"""RBAC-protected Admin API routes for RAG knowledge document management."""

from __future__ import annotations

import base64
import binascii
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai.embeddings.service import (
    EmbeddingService,
    SentenceTransformerEmbeddingProvider,
)
from app.ai.rag.models import KnowledgeAccessScope, KnowledgeDocumentStatus
from app.ai.rag.repository import KnowledgeRepository
from app.ai.rag.retrieval import RagRetrievalService
from app.ai.rag.retrieval_schemas import (
    KnowledgeSearchAPIRequest,
    RetrievalFilter,
    RetrievalResponse,
)
from app.ai.rag.schemas import (
    KnowledgeDocumentCreate,
    KnowledgeDocumentListResponse,
    KnowledgeDocumentResponse,
)
from app.ai.rag.service import KnowledgeIngestionService
from app.ai.rag.storage import DEFAULT_MAX_FILE_SIZE_BYTES, LocalDocumentStorage
from app.core.database import get_db_session
from app.core.redis import redis_manager
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.users.models import User

admin_rag_router = APIRouter(
    prefix="/admin/ai/knowledge",
    tags=["Admin RAG Knowledge Base"],
)
knowledge_search_router = APIRouter(
    prefix="/knowledge",
    tags=["RAG Knowledge Retrieval"],
)


def _get_rag_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> KnowledgeIngestionService:
    from app.ai.rag.cache import RetrievalCache

    storage = LocalDocumentStorage(Path("var/rag_documents"))
    embeddings = EmbeddingService(SentenceTransformerEmbeddingProvider())
    return KnowledgeIngestionService(
        session=session,
        storage=storage,
        embeddings=embeddings,
        cache=RetrievalCache(redis_client=redis_manager.client),
    )


class KnowledgeDocumentUploadRequest(BaseModel):
    """JSON/base64 document upload payload (no python-multipart dependency)."""

    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=3, max_length=120)
    content_base64: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=255)
    document_type: str = Field(min_length=1, max_length=64)
    source_owner: str = Field(min_length=1, max_length=120)
    product_id: uuid.UUID | None = None
    is_published: bool = False
    access_scope: KnowledgeAccessScope = KnowledgeAccessScope.PUBLIC


@admin_rag_router.post(
    "/documents",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and register a RAG knowledge document",
)
async def upload_knowledge_document(
    payload: KnowledgeDocumentUploadRequest,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
) -> KnowledgeDocumentResponse:
    from app.core.exceptions import BadRequestError

    try:
        content = base64.b64decode(payload.content_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise BadRequestError("Invalid base64-encoded document content.") from exc
    if len(content) > DEFAULT_MAX_FILE_SIZE_BYTES:
        raise BadRequestError(
            f"Document exceeds max size of {DEFAULT_MAX_FILE_SIZE_BYTES} bytes."
        )

    doc_meta = KnowledgeDocumentCreate(
        title=payload.title,
        document_type=payload.document_type,
        source_owner=payload.source_owner,
        product_id=payload.product_id,
        is_published=payload.is_published,
        access_scope=payload.access_scope,
    )
    return await service.register_document(
        payload=doc_meta,
        filename=payload.filename,
        content_type=payload.content_type,
        content=content,
        actor_id=current_user.id,
    )


@admin_rag_router.get(
    "/documents",
    response_model=KnowledgeDocumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="List registered RAG knowledge documents",
)
async def list_knowledge_documents(
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
    processing_status: Annotated[KnowledgeDocumentStatus | None, Query()] = None,
    document_type: Annotated[str | None, Query()] = None,
    product_id: Annotated[uuid.UUID | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> KnowledgeDocumentListResponse:
    return await service.list_documents(
        status=processing_status,
        document_type=document_type,
        product_id=product_id,
        limit=limit,
        offset=offset,
    )


@admin_rag_router.get(
    "/documents/{document_id}",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_200_OK,
    summary="Get knowledge document details and ingestion status",
)
async def get_knowledge_document(
    document_id: uuid.UUID,
    _current_user: Annotated[User, Depends(require_roles("admin", "support_agent"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
) -> KnowledgeDocumentResponse:
    return await service.get_document(document_id)


@admin_rag_router.post(
    "/documents/{document_id}/reprocess",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_200_OK,
    summary="Reprocess and create a new indexed version of a knowledge document",
)
async def reprocess_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
) -> KnowledgeDocumentResponse:
    return await service.reprocess_document(document_id, actor_id=current_user.id)


@admin_rag_router.post(
    "/documents/{document_id}/archive",
    response_model=KnowledgeDocumentResponse,
    status_code=status.HTTP_200_OK,
    summary="Archive and unpublish a knowledge document",
)
async def archive_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
) -> KnowledgeDocumentResponse:
    return await service.archive_document(document_id, actor_id=current_user.id)


@admin_rag_router.delete(
    "/documents/{document_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a knowledge document and its pgvector chunks",
)
async def delete_knowledge_document(
    document_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_roles("admin"))],
    service: Annotated[KnowledgeIngestionService, Depends(_get_rag_service)],
) -> None:
    await service.delete_document(document_id, actor_id=current_user.id)


@knowledge_search_router.post(
    "/search",
    response_model=RetrievalResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticated hybrid RAG knowledge retrieval",
)
async def search_knowledge_base(
    payload: KnowledgeSearchAPIRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> RetrievalResponse:
    """Retrieve grounded knowledge enforcing server-side RBAC access scope."""
    role_names = {r.name for r in getattr(current_user, "roles", [])}
    is_staff = bool(role_names & {"admin", "support_agent"})
    scope = (
        KnowledgeAccessScope.INTERNAL
        if is_staff and payload.include_internal
        else KnowledgeAccessScope.PUBLIC
    )
    from app.ai.rag.cache import RetrievalCache

    retrieval = RagRetrievalService(
        repository=KnowledgeRepository(session),
        embeddings=EmbeddingService(SentenceTransformerEmbeddingProvider()),
        cache=RetrievalCache(redis_client=redis_manager.client),
    )
    return await retrieval.retrieve(
        query=payload.query,
        filters=RetrievalFilter(
            product_id=payload.product_id,
            document_type=payload.document_type,
            access_scope=scope,
            published_only=True,
        ),
        strategy=payload.strategy,
        top_k=payload.top_k,
    )
