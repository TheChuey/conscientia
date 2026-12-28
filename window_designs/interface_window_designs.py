"""HTTP interface for window designs: ``/api/window-designs``.

GET    /api/window-designs        the saved designs
GET    /api/window-designs/{id}   one design with its widgets and files
POST   /api/window-designs        save a design; 409 when another design has its name
DELETE /api/window-designs/{id}   move a design to library/.trash
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from window_designs.logic_window_designs import window_designs
from window_designs.schemas_window_designs import Design, DesignSave, DesignSummary

__all__ = ["router"]

router = APIRouter(prefix="/api/window-designs", tags=["Window designs"])


def _invoke(func, *args):
    try:
        return func(*args)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"The file could not be written or read: {exc}") from exc


@router.get("")
def list_designs() -> dict[str, list[DesignSummary]]:
    return {"designs": _invoke(window_designs.list_designs)}


@router.get("/{design_id}")
def get_design(design_id: str) -> Design:
    return _invoke(window_designs.get, design_id)


@router.post("")
def save_design(request: DesignSave) -> DesignSummary:
    return _invoke(window_designs.save, request)


@router.delete("/{design_id}")
def delete_design(design_id: str) -> dict[str, str]:
    return {"trash": _invoke(window_designs.delete, design_id)}
