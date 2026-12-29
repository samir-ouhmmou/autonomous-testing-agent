from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import urlparse


class SecurityError(ValueError):
    """Raised when a URL, path, or untrusted input violates security rules."""


def _normalize_host_entry(entry: str) -> str:
    return entry.strip().lower().rstrip(".")


def validate_allowed_url(url: str, allowed_hosts: list[str]) -> str:
    """Validate that a URL uses http/https and targets a host in ALLOWED_HOSTS."""
    if not url or not isinstance(url, str):
        raise SecurityError("URL manquante ou invalide.")

    cleaned = url.strip()
    parsed = urlparse(cleaned)

    if parsed.scheme.lower() not in {"http", "https"}:
        raise SecurityError(f"Schema URL non autorise : {parsed.scheme or '(vide)'}.")

    if parsed.username is not None or parsed.password is not None:
        raise SecurityError("Les identifiants integres dans l'URL ne sont pas autorises.")

    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname:
        raise SecurityError("Nom d'hote manquant dans l'URL.")

    normalized_allowed = {_normalize_host_entry(h) for h in allowed_hosts if h.strip()}
    if not normalized_allowed:
        raise SecurityError("ALLOWED_HOSTS est vide : aucun domaine n'est autorise.")

    netloc_host = parsed.netloc.lower()
    if hostname not in normalized_allowed and netloc_host not in normalized_allowed:
        raise SecurityError(
            f"Domaine non autorise : '{hostname}'. Domaines permis : {sorted(normalized_allowed)}."
        )

    return cleaned


_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_untrusted_text(text: str, max_length: int = 8000) -> str:
    """Normalize and bound untrusted web page content before sending it to an LLM."""
    if not text:
        return ""
    cleaned = _CONTROL_CHARS_RE.sub("", text)
    cleaned = cleaned.replace("</untrusted_page_data>", "[/untrusted_page_data]")
    if len(cleaned) > max_length:
        return cleaned[:max_length] + "\n...[tronque]"
    return cleaned


def safe_resolve_under(base_dir: Path, relative_path: str) -> Path:
    """Resolve a user-supplied relative path strictly inside base_dir."""
    if not relative_path or "\x00" in relative_path:
        raise SecurityError("Chemin de fichier invalide.")
    base = base_dir.resolve()
    target = (base / relative_path).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise SecurityError("Acces refuse hors du dossier autorise.") from exc
    return target


def safe_filename_part(value: str, fallback: str = "item") -> str:
    """Convert arbitrary text to a safe filename segment."""
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", value or "").strip("_")
    return slug[:64] or fallback
