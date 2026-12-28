"""Data definitions of the window designs component."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class DesignAsset(BaseModel):
    """An uploaded image, video or other file that belongs to a design."""

    name: str = Field(min_length=1, max_length=255)
    type: str = Field(default="", max_length=100)  # the MIME type
    fileType: str = Field(default="others", max_length=20)  # the builder's own kind: image, video, audio or others
    content: str  # base64


class DesignSave(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    framework: Literal["tkinter", "customTk"]
    widgets: list[dict[str, Any]]  # the builder's own tree: {type, data, children}
    assets: list[DesignAsset] = Field(default_factory=list)
    replaces: str = ""  # the id of the design that is open; another design is only replaced with ``overwrite``
    overwrite: bool = False


class DesignSummary(BaseModel):
    id: str
    name: str
    framework: str
    saved_at: str


class Design(DesignSummary):
    widgets: list[dict[str, Any]]
    assets: list[DesignAsset]
