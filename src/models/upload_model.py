
"""Validated upload bytes shared by validators and the storage client."""

from dataclasses import dataclass


@dataclass(frozen=True)
class PreparedUpload:
    """Validated bytes with a server-assigned storage path."""

    content: bytes
    content_type: str
    object_path: str
    evidence: bool
    file_name: str = "evidence"
