from typing import Dict, List, Optional
from pydantic import BaseModel, field_validator, model_validator


class BibConfig(BaseModel):
    supported_types: List[str] = []
    allowed_fields: Dict[str, List[str]] = {}
    required_fields: Dict[str, List[str]] = {}
    bypass_types: List[str] = []

    @field_validator("supported_types", "bypass_types", mode="before")
    def _lower_list(cls, v):
        return [str(x).lower() for x in (v or [])]

    @field_validator("allowed_fields", mode="before")
    def _lower_allowed(cls, v):
        out = {}
        for k, lst in (v or {}).items():
            out[str(k).lower()] = [str(x).lower() for x in lst]
        return out

    @field_validator("required_fields", mode="before")
    def _lower_required(cls, v):
        out = {}
        for k, lst in (v or {}).items():
            out[str(k).lower()] = [str(x).lower() for x in lst]
        return out


class BibEntry(BaseModel):
    type_: str
    key: str
    fields: Dict[str, str] = {}
    raw: str = ""

    @field_validator("type_", mode="before")
    def _lower_type(cls, v):
        return str(v).lower()

    @field_validator("fields", mode="before")
    def _lower_field_keys(cls, v):
        return {str(k).lower(): v[k] for k in (v or {})}


class EntryReport(BaseModel):
    key: str
    type_: str
    missing_fields: List[str]
    ok: bool
    notes: List[str] = []