"""Data definitions of the app preview component."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class PreviewFile(BaseModel):
    """One file of the designed app, as the builder would put it in the exported zip."""

    name: str = Field(min_length=1, max_length=255)
    folder: str = Field(default="", max_length=255)
    content: str  # base64


class PreviewRequest(BaseModel):
    files: list[PreviewFile] = Field(min_length=1, max_length=500)


class PreviewStatus(BaseModel):
    state: Literal["off", "running", "closed", "failed"]
    error: str = ""
    install: str = ""  # the command that installs the libraries the app is missing
