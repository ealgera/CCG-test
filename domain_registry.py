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
        self._skills: dict[str, Path] = {}  # domein → SKILL.md pad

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

    def register_skill(self, domain: str, skill_path: Path) -> None:
        """Registreer een SKILL.md als implementatie voor alle primitieven van een domein.

        Leest de SKILL.md en genereert per primitief een handler-closure die
        de skill uitvoert. Deterministische primitieven (extract_text, extract_tables)
        voeren direct pymupdf4llm calls uit. AI-gestuurde primitieven (summarize_document,
        find_in_document) gebruiken een pydantic-ai sub-agent.

        Raises:
            DomainNotFoundError: als het domein niet in het manifest staat.
            FileNotFoundError: als skill_path niet bestaat.
        """
        if domain not in self._domains:
            raise DomainNotFoundError(f"Domein '{domain}' niet gevonden in manifest.")
        if not skill_path.exists():
            raise FileNotFoundError(f"SKILL.md niet gevonden: {skill_path}")
        self._skills[domain] = skill_path
        for prim in self._domains[domain].primitives:
            handler = _make_skill_handler(skill_path, domain, prim.name)
            self._implementations[(domain, prim.name)] = handler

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

    def register_documenten_skill(self) -> None:
        """Registreer het Documenten-domein via SKILL.md."""
        skill_path = Path(__file__).parent / ".agents" / "skills" / "documenten" / "SKILL.md"
        self.register_skill("Documenten", skill_path)

    def register_voeding_skill(self) -> None:
        """Registreer het Voeding-domein (calorietracker) via SKILL.md."""
        skill_path = Path(__file__).parent / ".agents" / "skills" / "voeding" / "SKILL.md"
        self.register_skill("Voeding", skill_path)


# ─────────────────────────────────────────────────────────────
# 4. Skill-dispatch: handlers voor SKILL.md-gebaseerde domeinen
# ─────────────────────────────────────────────────────────────

# Maximaal aantal pagina's per extractie (geheugenbeperking)
_MAX_SKILL_PAGES = 50

# Verbose-modus: extra output bij skill-dispatch
_verbose = False


def set_verbose(enabled: bool) -> None:
    """Zet verbose skill-logging aan of uit."""
    global _verbose
    _verbose = enabled


def _vlog(msg: str) -> None:
    """Print een verbose-bericht als _verbose aan staat."""
    if _verbose:
        print(f"     ⚙ {msg}")


def _make_skill_handler(skill_path: Path, domain: str, primitive: str) -> Callable:
    """Factory: genereert een closure die een skill-primitief uitvoert.

    Deterministische primitieven (extract_text, extract_tables) voeren
    direct pymupdf4llm/pymupdf calls uit. AI-gestuurde primitieven
    (summarize_document, find_in_document) gebruiken een pydantic-ai sub-agent.
    """
    dispatch_map: dict[str, Callable] = {
        # Documenten
        "extract_text": _skill_extract_text,
        "extract_tables": _skill_extract_tables,
        "summarize_document": _skill_summarize_document,
        "find_in_document": _skill_find_in_document,
        # Voeding
        "daily_summary": _skill_voeding_daily_summary,
        "list_meals": _skill_voeding_list_meals,
        "search_food": _skill_voeding_search_food,
        "log_weight": _skill_voeding_log_weight,
        "get_weight_logs": _skill_voeding_get_weight_logs,
        "get_trends": _skill_voeding_get_trends,
        "macro_report": _skill_voeding_macro_report,
    }
    impl = dispatch_map.get(primitive)
    if impl is not None:
        def handler(**params: Any) -> Any:
            return impl(skill_path=skill_path, **params)
        return handler

    # Fallback: onbekende primitief → NotImplementedError bij aanroep
    def fallback_handler(**params: Any) -> Any:
        raise NotImplementedError(
            f"Skill-primitief '{domain}/{primitive}' heeft geen handler in _make_skill_handler."
        )
    return fallback_handler


def _parse_pages(pages: str | None) -> list[int] | None:
    """Vertaal gebruikers-pagina string ('1,3,5' of '2-4') naar 0-indexed lijst."""
    if not pages:
        return None
    result: list[int] = []
    for part in str(pages).split(","):
        part = part.strip()
        if "-" in part:
            start, end = part.split("-", 1)
            result.extend(range(int(start) - 1, int(end)))
        else:
            result.append(int(part) - 1)
    return result


def _skill_extract_text(file_path: str, pages: str | None = None, **_: Any) -> str:
    """Extraheer tekst uit PDF als Markdown via pymupdf4llm."""
    import pymupdf4llm

    _vlog("Handler: _skill_extract_text (deterministisch)")
    _vlog(f"Bestand: {file_path}")
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF niet gevonden: {file_path}")
    page_list = _parse_pages(pages)
    if page_list is None:
        import pymupdf
        doc = pymupdf.open(str(path))
        total = len(doc)
        doc.close()
        _vlog(f"Pagina's in PDF: {total}")
        if total > _MAX_SKILL_PAGES:
            page_list = list(range(_MAX_SKILL_PAGES))
            _vlog(f"Beperkt tot {_MAX_SKILL_PAGES} pagina's")
    else:
        _vlog(f"Geselecteerde pagina's: {page_list}")
    _vlog("API-call: pymupdf4llm.to_markdown()")
    result = pymupdf4llm.to_markdown(str(path), pages=page_list)
    _vlog(f"Resultaat: {len(result)} tekens markdown")
    return result


def _skill_extract_tables(file_path: str, page: int | str | None = None, **_: Any) -> list[dict]:
    """Extraheer tabellen uit PDF via pymupdf."""
    import pymupdf

    _vlog("Handler: _skill_extract_tables (deterministisch)")
    _vlog(f"Bestand: {file_path}")
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF niet gevonden: {file_path}")
    doc = pymupdf.open(str(path))
    all_tables: list[dict] = []
    if page is not None:
        page_idx = int(page) - 1 if int(page) > 0 else 0
        pages_to_check = [doc[page_idx]]
        page_nums = [page_idx]
        _vlog(f"Pagina: {page_idx + 1}")
    else:
        pages_to_check = list(doc)
        page_nums = list(range(len(doc)))
        _vlog(f"Alle pagina's doorzoeken ({len(doc)} totaal)")
    _vlog("API-call: page.find_tables() per pagina")
    for page_num, pg in zip(page_nums, pages_to_check):
        finder = pg.find_tables()
        for table in finder.tables:
            all_tables.append({"page": page_num + 1, "rows": table.extract()})
    doc.close()
    _vlog(f"Resultaat: {len(all_tables)} tabellen gevonden")
    return all_tables


def _skill_summarize_document(
    file_path: str, instruction: str = "", skill_path: Path | None = None, **_: Any
) -> str:
    """Vat PDF samen via tekst-extractie + LLM sub-agent."""
    from pydantic_ai import Agent

    _vlog("Handler: _skill_summarize_document (AI-gestuurd)")
    _vlog(f"Bestand: {file_path}")
    if instruction:
        _vlog(f"Instructie: {instruction}")

    md_text = _skill_extract_text(file_path)
    if not md_text.strip():
        return "Geen tekst gevonden in het document."

    truncated = len(md_text) > 30_000
    if truncated:
        md_text = md_text[:30_000] + "\n\n[... document ingekort voor samenvatting ...]"
        _vlog(f"Document ingekort: 30.000 van {len(md_text)} tekens")

    skill_context = ""
    if skill_path and skill_path.exists():
        skill_context = f"\n\nSkill-referentie:\n{skill_path.read_text(encoding='utf-8')[:2000]}"
        _vlog(f"SKILL.md geladen: {skill_path}")

    instruction_text = f" Instructie: {instruction}" if instruction else ""
    prompt = (
        f"Vat het volgende document samen in het Nederlands.{instruction_text}\n\n"
        f"Document:\n{md_text}{skill_context}"
    )
    _vlog(f"LLM-prompt: {len(prompt)} tekens → gemini-flash-lite")
    agent: Agent[None, str] = Agent(
        model="google-gla:gemini-flash-lite-latest",
        output_type=str,
        system_prompt="Je bent een document-samenvatter. Geef een beknopte, informatieve samenvatting.",
    )
    result = agent.run_sync(prompt)
    _vlog(f"LLM-resultaat: {len(result.output)} tekens")
    return result.output


def _skill_find_in_document(
    file_path: str, query: str, skill_path: Path | None = None, **_: Any
) -> str:
    """Doorzoek PDF op vraag/trefwoord via tekst-extractie + LLM sub-agent."""
    from pydantic_ai import Agent

    _vlog("Handler: _skill_find_in_document (AI-gestuurd)")
    _vlog(f"Bestand: {file_path}")
    _vlog(f"Zoekvraag: {query}")

    md_text = _skill_extract_text(file_path)
    if not md_text.strip():
        return "Geen tekst gevonden in het document."

    if len(md_text) > 30_000:
        md_text = md_text[:30_000] + "\n\n[... document ingekort ...]"

    skill_context = ""
    if skill_path and skill_path.exists():
        skill_context = f"\n\nSkill-referentie:\n{skill_path.read_text(encoding='utf-8')[:2000]}"
        _vlog(f"SKILL.md geladen: {skill_path}")

    prompt = (
        f"Zoek in het volgende document naar informatie over: {query}\n"
        f"Geef relevante passages terug in het Nederlands. "
        f"Als er niets gevonden wordt, zeg dat dan.\n\n"
        f"Document:\n{md_text}{skill_context}"
    )
    _vlog(f"LLM-prompt: {len(prompt)} tekens → gemini-flash-lite")
    agent: Agent[None, str] = Agent(
        model="google-gla:gemini-flash-lite-latest",
        output_type=str,
        system_prompt="Je bent een document-doorzoeker. Vind en citeer relevante passages.",
    )
    result = agent.run_sync(prompt)
    _vlog(f"LLM-resultaat: {len(result.output)} tekens")
    return result.output


# ─────────────────────────────────────────────────────────────
# 4b. Voeding Skill-handlers — HTTP calls naar lokale calorietracker
# ─────────────────────────────────────────────────────────────

_VOEDING_BASE_URL = "http://127.0.0.1:8001"


def _voeding_get(endpoint: str, params: dict | None = None) -> Any:
    """Helper: GET request naar de calorietracker API."""
    import requests

    url = f"{_VOEDING_BASE_URL}{endpoint}"
    _vlog(f"HTTP GET {url} params={params}")
    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        _vlog(f"HTTP {resp.status_code} — {len(str(data))} tekens response")
        return data
    except requests.ConnectionError:
        raise ConnectionError(
            f"Calorietracker server niet bereikbaar op {_VOEDING_BASE_URL}"
        )


def _voeding_post(endpoint: str, body: dict) -> Any:
    """Helper: POST request naar de calorietracker API."""
    import requests

    url = f"{_VOEDING_BASE_URL}{endpoint}"
    _vlog(f"HTTP POST {url} body={body}")
    try:
        resp = requests.post(url, json=body, timeout=10)
        resp.raise_for_status()
        data = resp.json()
        _vlog(f"HTTP {resp.status_code} — {len(str(data))} tekens response")
        return data
    except requests.ConnectionError:
        raise ConnectionError(
            f"Calorietracker server niet bereikbaar op {_VOEDING_BASE_URL}"
        )


def _skill_voeding_daily_summary(date: str = "", **_: Any) -> dict:
    """Dagelijks overzicht: calorieën, macro's, signalen."""
    from datetime import date as date_cls

    _vlog("Handler: _skill_voeding_daily_summary (deterministisch)")
    if not date:
        date = str(date_cls.today())
    _vlog(f"Datum: {date}")
    return _voeding_get("/api/v1/meals/summary/daily", {"date": date})


def _skill_voeding_list_meals(
    date_from: str = "", date_to: str = "", **_: Any
) -> list:
    """Haal maaltijden op, optioneel gefilterd op datum."""
    _vlog("Handler: _skill_voeding_list_meals (deterministisch)")
    params: dict[str, str] = {}
    if date_from:
        params["date_from"] = date_from
    if date_to:
        params["date_to"] = date_to
    _vlog(f"Filters: {params or 'geen'}")
    return _voeding_get("/api/v1/meals/", params or None)


def _skill_voeding_search_food(query: str, **_: Any) -> list:
    """Zoek voedingsmiddelen op naam of merk."""
    _vlog("Handler: _skill_voeding_search_food (deterministisch)")
    _vlog(f"Zoekterm: {query}")
    return _voeding_get("/api/v1/food-items/search/", {"query": query, "limit": 10})


def _skill_voeding_log_weight(
    weight_kg: float | str, log_date: str = "", **_: Any
) -> dict:
    """Registreer een gewichtsmeting."""
    from datetime import date as date_cls

    _vlog("Handler: _skill_voeding_log_weight (deterministisch)")
    if not log_date:
        log_date = str(date_cls.today())
    _vlog(f"Gewicht: {weight_kg} kg op {log_date}")
    return _voeding_post(
        "/api/v1/users/me/weight-logs",
        {"weight_kg": float(weight_kg), "log_date": log_date},
    )


def _skill_voeding_get_weight_logs(limit: int | str = 30, **_: Any) -> list:
    """Haal recente gewichtsmetingen op."""
    _vlog("Handler: _skill_voeding_get_weight_logs (deterministisch)")
    _vlog(f"Limit: {limit}")
    return _voeding_get("/api/v1/users/me/weight-logs", {"limit": int(limit)})


def _skill_voeding_get_trends(
    start_date: str, end_date: str, **_: Any
) -> dict:
    """Haal trendrapport op."""
    _vlog("Handler: _skill_voeding_get_trends (deterministisch)")
    _vlog(f"Periode: {start_date} → {end_date}")
    return _voeding_get(
        "/api/v1/reports/trends",
        {"start_date": start_date, "end_date": end_date},
    )


def _skill_voeding_macro_report(
    start_date: str, end_date: str, **_: Any
) -> dict:
    """Haal macro-balansrapport op."""
    _vlog("Handler: _skill_voeding_macro_report (deterministisch)")
    _vlog(f"Periode: {start_date} → {end_date}")
    return _voeding_get(
        "/api/v1/reports/macro-balance",
        {"start_date": start_date, "end_date": end_date},
    )


# ─────────────────────────────────────────────────────────────
# 5. Google Tasks implementaties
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
