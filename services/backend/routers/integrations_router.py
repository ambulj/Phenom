"""Hardened Gmail/Calendar Preview & Obsidian Vault Sync Router (Phase 71-02)."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.backend.schemas.holo_workspace_schemas import Rule8ViolationError

router = APIRouter(tags=["integrations"])


class IntegrationPreviewPayload(BaseModel):
    kind: str  # "gmail_draft" | "calendar_event"
    to_addr: Optional[str] = None
    subject: Optional[str] = None
    body: Optional[str] = ""
    title: Optional[str] = None
    start_iso: Optional[str] = None
    end_iso: Optional[str] = None
    confirmed: bool = False


class VaultSyncPayload(BaseModel):
    note_rel_path: str
    content: str


@router.post("/api/integrations/preview-card")
async def integration_preview_card(payload: IntegrationPreviewPayload):
    """Builds a Rule 9 preview card for Gmail draft or Calendar event creation (Phase 68-03)."""
    from services.backend.integrations.hardened_integrations import (
        build_calendar_create_preview,
        build_gmail_draft_preview,
    )

    try:
        if payload.kind == "gmail_draft":
            return build_gmail_draft_preview(
                to_addr=payload.to_addr or "",
                subject=payload.subject or "",
                body=payload.body or "",
                confirmed=payload.confirmed,
            ).model_dump()
        return build_calendar_create_preview(
            title=payload.title or "",
            start_iso=payload.start_iso or "",
            end_iso=payload.end_iso or "",
            confirmed=payload.confirmed,
        ).model_dump()
    except Rule8ViolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/integrations/vault/sync")
async def vault_sync_endpoint(payload: VaultSyncPayload):
    """Writes a vault/ note with atomic .bak backup (Phase 68-03)."""
    from services.backend.integrations.hardened_integrations import sync_vault_note_with_backup

    try:
        return sync_vault_note_with_backup(payload.note_rel_path, payload.content).model_dump()
    except Rule8ViolationError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
