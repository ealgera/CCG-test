# Feature: Google Tasks MCP Server

> Het implementerende agent moet documentatie en codebase-patronen valideren vóór implementatie.
> Let extra op imports — de `mcp` SDK heeft twee API-niveaus: `FastMCP` (high-level) en `Server` (low-level). Gebruik `FastMCP`.

## Feature Description

Bouw een standalone Python MCP server die Google Tasks beheert via de Google Tasks REST API. De server exposeert vier primitieven als MCP tools: `list_tasks`, `create_task`, `complete_task`, `update_task`. Auth via OAuth 2.0 met `credentials.json` + `token.json` (credentials al aanwezig in projectmap). De server draait lokaal via stdio transport en wordt getest als standalone applicatie — niet gekoppeld aan de ontleder in deze fase.

## User Story

Als gebruiker van de Sage Ontleder PoC  
wil ik een werkende MCP server voor Google Tasks  
zodat de ontleder in een volgende fase taken echt kan aanmaken, opvragen en bijwerken

## Problem Statement

De ontleder simuleert nu alle domeinacties — hij identificeert wát er gedaan moet worden maar doet het niet. Voor de MyClaw-PoC is het waardevol om één domein end-to-end te laten werken: vraag → ontleding → echte uitvoering. Google Tasks is het startpunt omdat het eenvoudig is, in het Google-ecosysteem past, en credentials al beschikbaar zijn.

## Solution Statement

Schrijf `tasks_mcp_server.py`: een MCP server met `FastMCP` die vier tools biedt op basis van de Google Tasks v1 API. Auth via de standaard Google OAuth flow (InstalledAppFlow). Server draait via stdio. Geen koppeling met ontleder in deze fase — standalone testen via `mcp dev` of directe stdio-aanroep.

## Feature Metadata

**Feature Type**: New Capability  
**Estimated Complexity**: Medium  
**Primary Systems Affected**: Nieuw bestand `tasks_mcp_server.py`, `domains.json` uitbreiden, `testset.json` uitbreiden  
**Dependencies**: `mcp[cli]`, `google-api-python-client`, `google-auth-oauthlib`

---

## CONTEXT REFERENCES

### Relevante bestanden — VERPLICHT LEZEN VOOR IMPLEMENTATIE

- `domains.json` (volledig) — Structuur van een domein (name, description, context_vars, primitives met name/description/parameters). Taken-domein moet exact dit formaat volgen.
- `ontleder_cli.py` (regels 1–80) — Imports, `load_registry()`, `Primitive`/`Domain` Pydantic modellen. Nieuwe server hoeft dit niet te kennen maar de structuur van `domains.json` moet compatibel blijven.
- `testset.json` (eerste 5 entries) — Formaat van een testvraag: `id`, `category`, `question`, `notes`, `expected.domains`, `expected.steps`, `expected.gaps`.
- `pyproject.toml` — Python 3.12+, uv als package manager, ruff line-length 120, select E/F/I, ignore E701.
- `.gitignore` — `credentials.json` en `token.json` staan er al in.

### Nieuwe bestanden aanmaken

- `tasks_mcp_server.py` — De MCP server implementatie
- Geen extra testbestand — validatie via `mcp dev` en handmatige tool-aanroepen

### Uitbreiden

- `domains.json` — Taken-domein toevoegen (zie structuur hieronder)
- `testset.json` — 4–5 testvragen toevoegen voor Taken-domein

---

## PATRONEN VOLGEN

**Package manager:** `uv add <package>` (niet pip)

**Ruff config:**
```
line-length = 120
select = ["E", "F", "I"]
ignore = ["E701"]
```

**Bestandsnaamconventie:** snake_case (`tasks_mcp_server.py`)

**Domains.json structuur** (exact dit format voor Taken-domein):
```json
"Taken": {
  "name": "Taken",
  "description": "...",
  "context_vars": [],
  "primitives": [
    {
      "name": "list_tasks",
      "description": "...",
      "parameters": ["tasklist_id"]
    }
  ]
}
```

**MCP FastMCP patroon:**
```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("Google Tasks")

@mcp.tool()
def list_tasks(tasklist_id: str) -> list[dict]:
    """..."""
    ...

if __name__ == "__main__":
    mcp.run()
```

**Google Tasks auth patroon:**
```python
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/tasks"]
CREDENTIALS_FILE = Path(__file__).parent / "credentials.json"
TOKEN_FILE = Path(__file__).parent / "token.json"

def get_service():
    creds = None
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(CREDENTIALS_FILE), SCOPES)
            creds = flow.run_local_server(port=0)
        TOKEN_FILE.write_text(creds.to_json())
    return build("tasks", "v1", credentials=creds)
```

---

## IMPLEMENTATIEPLAN

### Fase 1: Dependencies installeren

Voeg dependencies toe via uv:
```bash
uv add "mcp[cli]" google-api-python-client google-auth-oauthlib google-auth-httplib2
```

Controleer dat `pyproject.toml` bijgewerkt is.

### Fase 2: `tasks_mcp_server.py` bouwen

Vier tools implementeren op basis van Google Tasks v1 API:

**`list_tasks(tasklist_id: str) -> list[dict]`**
- Roept `service.tasks().list(tasklist=tasklist_id, showCompleted=False, maxResults=50).execute()`
- Geeft lijst van `{id, title, notes, due, status}` terug
- Als `tasklist_id` leeg is: gebruik eerste tasklist uit `service.tasklists().list().execute()`

**`create_task(title: str, notes: str = "", tasklist_id: str = "") -> dict`**
- Roept `service.tasks().insert(tasklist=tasklist_id, body={title, notes}).execute()`
- Geeft `{id, title, status}` terug

**`complete_task(task_id: str, tasklist_id: str = "") -> dict`**
- Roept `service.tasks().update(tasklist=tasklist_id, task=task_id, body={"status": "completed"}).execute()`

**`update_task(task_id: str, title: str = "", notes: str = "", due: str = "", tasklist_id: str = "") -> dict`**
- Roept `service.tasks().patch(...)` met alleen gevulde velden
- `due` formaat: RFC 3339, bijv. `"2026-04-10T00:00:00Z"`

**Default tasklist:** Als `tasklist_id` niet opgegeven, gebruik `@default` (Google Tasks standaard lijstnaam).

### Fase 3: `domains.json` uitbreiden

Voeg Taken-domein toe met exact hetzelfde formaat als de bestaande 6 domeinen:

```json
"Taken": {
  "name": "Taken",
  "description": "Taakbeheer via Google Tasks: opvragen, aanmaken, afronden en bijwerken van taken.",
  "context_vars": [],
  "primitives": [
    {"name": "list_tasks", "description": "Haal de lijst van openstaande taken op.", "parameters": ["tasklist_id"]},
    {"name": "create_task", "description": "Maak een nieuwe taak aan met titel en optionele notitie of deadline.", "parameters": ["title", "notes", "due", "tasklist_id"]},
    {"name": "complete_task", "description": "Markeer een taak als afgerond.", "parameters": ["task_id", "tasklist_id"]},
    {"name": "update_task", "description": "Pas de titel, notitie of deadline van een bestaande taak aan.", "parameters": ["task_id", "title", "notes", "due", "tasklist_id"]}
  ]
}
```

### Fase 4: `testset.json` uitbreiden

Voeg 4–5 testvragen toe voor categorie `Taken`. Gebruik bestaande ID-reeks — kies `T1`–`T5`. Formaat exact als bestaande entries:

Minimale set:
- `T1`: "Wat staat er op mijn takenlijst?" → `list_tasks`
- `T2`: "Maak een taak aan: boodschappen doen" → `create_task`
- `T3`: "Markeer taak 'boodschappen doen' als klaar" → `complete_task`
- `T4`: "Verander de deadline van mijn tandarts-taak naar volgende week" → `update_task`
- `T5`: "Voeg een taak toe voor morgen: belasting aangifte indienen" → `create_task` (met due datum)

---

## STAP-VOOR-STAP TAKEN

### TASK 1: Dependencies installeren
- **EXECUTE**: `uv add "mcp[cli]" google-api-python-client google-auth-oauthlib google-auth-httplib2`
- **VALIDATE**: `uv run python -c "from mcp.server.fastmcp import FastMCP; from googleapiclient.discovery import build; print('OK')"` — moet `OK` printen
- **GOTCHA**: Gebruik `uv add`, niet `pip install`

### TASK 2: CREATE `tasks_mcp_server.py`
- **IMPLEMENT**: FastMCP server met 4 tools + Google Tasks OAuth auth
- **PATTERN**: Zie "Google Tasks auth patroon" en "MCP FastMCP patroon" hierboven
- **IMPORTS**: `from pathlib import Path`, `from mcp.server.fastmcp import FastMCP`, Google auth imports
- **GOTCHA**: `get_service()` aanroepen buiten tool-decorators zodat auth éénmalig is bij serverstart, niet per tool-call
- **GOTCHA**: `tasklist_id` default op `"@default"` als leeg — Google Tasks accepteert dit als de standaard lijst
- **VALIDATE**: `uv run python tasks_mcp_server.py --help` of `uv run mcp dev tasks_mcp_server.py`

### TASK 3: Handmatige auth-test
- **EXECUTE**: `uv run python -c "from tasks_mcp_server import get_service; s = get_service(); print(s.tasklists().list().execute())"`
- **DOEL**: Browser opent → OAuth consent → `token.json` wordt aangemaakt → tasklists worden geprint
- **VALIDATE**: `token.json` bestaat daarna in projectmap

### TASK 4: UPDATE `domains.json` — Taken-domein toevoegen
- **IMPLEMENT**: Voeg `"Taken"` toe als zevende domein, exact volgens bestaand formaat
- **VALIDATE**: `uv run python -c "from ontleder_cli import load_registry; r = load_registry('domains.json', {}); print(list(r.keys()))"` — `Taken` moet in de lijst staan

### TASK 5: UPDATE `testset.json` — T1–T5 toevoegen
- **IMPLEMENT**: 4–5 testvragen voor `Taken` categorie, formaat exact als bestaande entries
- **VALIDATE**: `uv run python -c "import json; t = json.load(open('testset.json')); print([x['id'] for x in t if x['category']=='Taken'])"` — moet `['T1', 'T2', ...]` tonen

### TASK 6: Batch draaien en score meten
- **EXECUTE**: `uv run python ontleder_cli.py --batch` gevolgd door `uv run python scorer.py --compare`
- **DOEL**: Score op nieuwe Taken-vragen meten; bestaande score mag niet dalen
- **VALIDATE**: Score ≥ 90% op Taken-categorie, totaalscore niet onder 93%

### TASK 7: Ruff check
- **EXECUTE**: `uv run ruff check tasks_mcp_server.py`
- **VALIDATE**: Geen fouten

---

## TESTSTRATEGIE

Geen unit tests (conform projectstandaard — validatie via batch + scorer).

**Handmatige validatie (standalone server):**
1. `uv run mcp dev tasks_mcp_server.py` — MCP Inspector opent in browser
2. Roep `list_tasks` aan — echte taken zichtbaar
3. Roep `create_task` aan met `title="Test MCP"` — taak verschijnt in Google Tasks app
4. Roep `complete_task` aan met het verkregen task_id — taak markeert als klaar

**Regressietest ontleder:**
- Batch draaien na `domains.json` en `testset.json` updates
- Score vergelijken met baseline (95%, Batch-16)

---

## VALIDATIECOMMANDO'S

```bash
# Level 1: Syntax
uv run ruff check tasks_mcp_server.py

# Level 2: Import check
uv run python -c "from tasks_mcp_server import get_service; print('imports OK')"

# Level 3: Auth + API
uv run python -c "from tasks_mcp_server import get_service; s = get_service(); print(s.tasklists().list().execute())"

# Level 4: Registry check na domains.json update
uv run python -c "from ontleder_cli import load_registry; r = load_registry('domains.json', {}); print(list(r.keys()))"

# Level 5: Batch + score
uv run python ontleder_cli.py --batch
uv run python scorer.py --compare
```

---

## ACCEPTATIECRITERIA

- [ ] `tasks_mcp_server.py` start zonder fouten via `uv run mcp dev tasks_mcp_server.py`
- [ ] Eerste `token.json` wordt aangemaakt na OAuth-consent
- [ ] `list_tasks` geeft echte taken terug vanuit Google Tasks
- [ ] `create_task` maakt een taak aan die zichtbaar is in de Google Tasks app
- [ ] `complete_task` markeert die taak als afgerond
- [ ] `domains.json` bevat Taken als zevende domein in correct formaat
- [ ] `testset.json` bevat T1–T5 in correct formaat
- [ ] Ontleder-batch score blijft ≥ 93% (geen regressie)
- [ ] `ruff check tasks_mcp_server.py` geeft geen fouten

---

## COMPLETION CHECKLIST

- [ ] Task 1: dependencies geïnstalleerd, imports werken
- [ ] Task 2: `tasks_mcp_server.py` aangemaakt met 4 tools
- [ ] Task 3: handmatige auth geslaagd, `token.json` aangemaakt
- [ ] Task 4: `domains.json` uitgebreid met Taken
- [ ] Task 5: `testset.json` uitgebreid met T1–T5
- [ ] Task 6: batch gedraaid, score ≥ 93%
- [ ] Task 7: ruff schoon

---

## NOTES

**Scope van dit plan (Fase A):** Standalone MCP server — de ontleder wordt nog NIET verbonden. De ontleder blijft simuleren. Koppeling is Fase B (apart plan).

**Default tasklist:** `"@default"` werkt als tasklist_id in de Google Tasks API. Gebruikers hebben typisch één lijst. Geen extra logic nodig om de eerste lijst op te halen, tenzij de gebruiker meerdere lijsten heeft en een specifieke wil.

**MCP SDK versie-opmerking:** De `mcp` package heeft een high-level `FastMCP` interface (aanbevolen) en een low-level `Server` interface. Gebruik altijd `FastMCP` voor nieuwe servers. Importpad: `from mcp.server.fastmcp import FastMCP`. Valideer dit bij installatie — de SDK is actief in ontwikkeling.

**Google Tasks API quota:** Geen zorgen voor PoC-gebruik. Default quota is ruim voldoende (1M requests/dag).

**Geen async nodig:** FastMCP ondersteunt synchrone tools. Google Tasks API client is synchroon. Geen asyncio nodig in deze implementatie.
