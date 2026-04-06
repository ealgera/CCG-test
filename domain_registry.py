"""
domain_registry.py — DomainRegistry: centrale dispatch-laag voor Sage PA.

Laadt domains.json als capability manifest, registreert Python-implementaties
per domein/primitief, en dispatcht ontleder-output naar echte API-calls.
"""

import json
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field
from pydantic_ai import FunctionToolset

# ─────────────────────────────────────────────────────────────
# 1. Manifest-modellen (verplaatst vanuit ontleder_cli.py)
# ─────────────────────────────────────────────────────────────


class Primitive(BaseModel):
    name: str
    description: str
    parameters: list[str] = Field(default_factory=list)


class Domain(BaseModel):
    name: str
    description: str
    context_vars: dict[str, str] = Field(default_factory=dict)
    primitives: list[Primitive]


def load_registry(path: Path, context: dict | None = None) -> dict[str, Domain]:
    """Laad MCP capability manifest uit domains.json en los context_vars op."""
    if context is None:
        context = {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    domains: dict[str, Domain] = {}
    for key, entry in raw.items():
        resolved_vars = {var: str(context.get(var, "")) for var in entry.get("context_vars", [])}
        domains[key] = Domain(
            name=entry["name"],
            description=entry["description"],
            context_vars=resolved_vars,
            primitives=[Primitive(**p) for p in entry["primitives"]],
        )
    return domains


# ─────────────────────────────────────────────────────────────
# 2. Exceptions
# ─────────────────────────────────────────────────────────────


class DomainNotFoundError(KeyError):
    pass


class PrimitiveNotFoundError(KeyError):
    pass


# ─────────────────────────────────────────────────────────────
# 3. DomainRegistry
# ─────────────────────────────────────────────────────────────


class DomainRegistry:
    """Centrale registry die domein-implementaties beheert en dispatcht."""

    def __init__(self, domains: dict[str, Domain]) -> None:
        self._domains = domains
        self._implementations: dict[tuple[str, str], Callable] = {}

    @classmethod
    def from_json(cls, path: str | Path, context: dict | None = None) -> "DomainRegistry":
        """Laad registry vanuit domains.json, optioneel met USER_CONTEXT voor context_vars."""
        return cls(load_registry(Path(path), context))

    # ── Registratie ─────────────────────────────────────────

    def register(self, domain: str, primitive: str, fn: Callable) -> None:
        """Registreer een Python callable als implementatie voor domain/primitive.

        Raises:
            DomainNotFoundError: als het domein niet in het manifest staat.
            PrimitiveNotFoundError: als de primitief niet in het domein staat.
        """
        if domain not in self._domains:
            raise DomainNotFoundError(f"Domein '{domain}' niet gevonden in manifest.")
        known = {p.name for p in self._domains[domain].primitives}
        if primitive not in known:
            raise PrimitiveNotFoundError(f"Primitief '{primitive}' niet gevonden in domein '{domain}'.")
        self._implementations[(domain, primitive)] = fn

    # ── Dispatch ─────────────────────────────────────────────

    def dispatch(self, domain: str, primitive: str, params: dict) -> Any:
        """Roep de geregistreerde implementatie aan voor domain/primitive met **params.

        Raises:
            DomainNotFoundError: als het domein niet in het manifest staat.
            PrimitiveNotFoundError: als de primitief niet in het domein staat.
            NotImplementedError: als er geen implementatie geregistreerd is.
        """
        if domain not in self._domains:
            raise DomainNotFoundError(f"Domein '{domain}' niet gevonden in manifest.")
        known = {p.name for p in self._domains[domain].primitives}
        if primitive not in known:
            raise PrimitiveNotFoundError(f"Primitief '{primitive}' niet gevonden in domein '{domain}'.")
        key = (domain, primitive)
        if key not in self._implementations:
            raise NotImplementedError(
                f"Primitief '{domain}/{primitive}' heeft geen geregistreerde implementatie."
            )
        return self._implementations[key](**params)

    # ── Introspectie ─────────────────────────────────────────

    def is_implemented(self, domain: str, primitive: str) -> bool:
        """Geef True als er een implementatie geregistreerd is voor domain/primitive."""
        return (domain, primitive) in self._implementations

    def list_domains(self) -> list[str]:
        """Geef alle bekende domeinen terug (uit manifest)."""
        return list(self._domains.keys())

    def list_primitives(self, domain: str) -> list[str]:
        """Geef alle primitieven van een domein terug.

        Raises:
            DomainNotFoundError: als het domein niet in het manifest staat.
        """
        if domain not in self._domains:
            raise DomainNotFoundError(f"Domein '{domain}' niet gevonden in manifest.")
        return [p.name for p in self._domains[domain].primitives]

    def implementation_coverage(self) -> dict[str, dict]:
        """Geef per domein het aantal totale en geïmplementeerde primitieven terug."""
        result: dict[str, dict] = {}
        for domain_name, domain in self._domains.items():
            total = len(domain.primitives)
            implemented = sum(1 for p in domain.primitives if (domain_name, p.name) in self._implementations)
            result[domain_name] = {"total": total, "implemented": implemented}
        return result

    # ── Toolset-generatie ────────────────────────────────────

    def to_toolset(self) -> FunctionToolset:
        """Genereer een pydantic-ai FunctionToolset van alle geregistreerde implementaties.

        Tool-namen worden genamespaced als Domein__primitief (bijv. Taken__list_tasks).
        Pydantic-ai vertaalt deze automatisch naar Gemini FunctionDeclarations.
        """
        toolset = FunctionToolset()
        for (domain, primitive), fn in self._implementations.items():
            # Beschrijving uit manifest als single source of truth
            prim_obj = next(
                (p for p in self._domains[domain].primitives if p.name == primitive), None
            )
            description = prim_obj.description if prim_obj else fn.__doc__ or ""
            name = f"{domain}__{primitive}"
            toolset.add_function(fn, name=name, description=description)
        return toolset

    # ── Convenience-registratie ─────────────────────────────

    def register_taken(self) -> None:
        """Registreer de 4 Google Tasks implementaties bij het Taken-domein."""
        self.register("Taken", "list_tasks", _taken_list_tasks)
        self.register("Taken", "create_task", _taken_create_task)
        self.register("Taken", "complete_task", _taken_complete_task)
        self.register("Taken", "update_task", _taken_update_task)


# ─────────────────────────────────────────────────────────────
# 4. Google Tasks implementaties
#    Pure functies zonder MCP-decorators. Auth-logica gekopieerd
#    uit tasks_mcp_server.py (TODO: naar gedeeld auth-module zodra
#    meerdere Google domeinen auth nodig hebben).
# ─────────────────────────────────────────────────────────────

from google.auth.transport.requests import Request  # noqa: E402
from google.oauth2.credentials import Credentials  # noqa: E402
from google_auth_oauthlib.flow import InstalledAppFlow  # noqa: E402
from googleapiclient.discovery import build  # noqa: E402

_TASKS_SCOPES = ["https://www.googleapis.com/auth/tasks"]
_CREDENTIALS_FILE = Path(__file__).parent / "credentials.json"
_TOKEN_FILE = Path(__file__).parent / "token.json"

_tasks_service = None


def _get_tasks_service():
    """Lazy OAuth 2.0 init voor Google Tasks API."""
    global _tasks_service
    if _tasks_service is not None:
        return _tasks_service

    if not _CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"Google OAuth credentials niet gevonden: {_CREDENTIALS_FILE}. "
            "Download credentials.json via Google Cloud Console."
        )

    creds = None
    if _TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(_TOKEN_FILE), _TASKS_SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(_CREDENTIALS_FILE), _TASKS_SCOPES)
            creds = flow.run_local_server(port=0)
        _TOKEN_FILE.write_text(creds.to_json())
    _tasks_service = build("tasks", "v1", credentials=creds)
    return _tasks_service


def _taken_list_tasks(tasklist_id: str = "@default") -> list[dict]:
    """Haal de lijst van openstaande taken op uit Google Tasks."""
    result = _get_tasks_service().tasks().list(tasklist=tasklist_id, showCompleted=False, maxResults=50).execute()
    items = result.get("items", [])
    return [
        {
            "id": t["id"],
            "title": t.get("title", ""),
            "notes": t.get("notes", ""),
            "due": t.get("due", ""),
            "status": t.get("status", ""),
        }
        for t in items
    ]


def _to_api_due(due: str) -> str:
    """Zet YYYY-MM-DD om naar RFC 3339 voor de Google Tasks API."""
    if due and "T" not in due:
        return due + "T00:00:00Z"
    return due


def _taken_create_task(title: str, notes: str = "", due: str = "", tasklist_id: str = "@default") -> dict:
    """Maak een nieuwe taak aan in Google Tasks. due-formaat: YYYY-MM-DD, bijv. '2026-04-10'."""
    body: dict = {"title": title}
    if notes:
        body["notes"] = notes
    if due:
        body["due"] = _to_api_due(due)
    result = _get_tasks_service().tasks().insert(tasklist=tasklist_id, body=body).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}


def _taken_complete_task(task_id: str, tasklist_id: str = "@default") -> dict:
    """Markeer een taak als afgerond in Google Tasks."""
    result = _get_tasks_service().tasks().update(
        tasklist=tasklist_id, task=task_id, body={"id": task_id, "status": "completed"}
    ).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}


def _taken_update_task(
    task_id: str, title: str = "", notes: str = "", due: str = "", tasklist_id: str = "@default"
) -> dict:
    """Pas de titel, notitie of deadline van een bestaande taak aan. due-formaat: YYYY-MM-DD."""
    body: dict = {"id": task_id}
    if title:
        body["title"] = title
    if notes:
        body["notes"] = notes
    if due:
        body["due"] = _to_api_due(due)
    result = _get_tasks_service().tasks().patch(tasklist=tasklist_id, task=task_id, body=body).execute()
    return {"id": result["id"], "title": result.get("title", ""), "status": result.get("status", "")}
