"""HTTP interface for the app preview: ``/api/app-preview``.

POST   /api/app-preview   open the designed window, in place of the one that is open
GET    /api/app-preview   whether it is open, was closed or failed
DELETE /api/app-preview   close it

Public API: ``app_preview`` (the server calls its ``close()`` when it stops).
"""
from __future__ import annotations

from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request

from app_preview.logic_app_preview import app_preview
from app_preview.schemas_app_preview import PreviewRequest, PreviewStatus

__all__ = ["app_preview", "router"]

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def _only_from_this_computer(request: Request) -> None:
    """The preview runs the code it is sent, so a website that is open in the browser may not send it any."""
    origin = request.headers.get("origin")
    if origin is not None and urlsplit(origin).hostname not in LOCAL_HOSTS:
        raise HTTPException(status_code=403, detail="The preview can only be used from the builder on this computer.")


router = APIRouter(prefix="/api/app-preview", tags=["App preview"], dependencies=[Depends(_only_from_this_computer)])


@router.post("")
def start_preview(request: PreviewRequest) -> PreviewStatus:
    try:
        return app_preview.start(request.files)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"The preview could not start: {exc}") from exc


@router.get("")
def preview_status() -> PreviewStatus:
    return app_preview.status()


@router.delete("")
def stop_preview() -> PreviewStatus:
    return app_preview.stop()
