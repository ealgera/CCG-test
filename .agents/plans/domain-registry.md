# Feature: B-08 — DomainRegistry + PA-uitvoering

The following plan should be complete, but validate documentation and codebase patterns before you start implementing.
Pay special attention to naming of existing utils, types, and models. Import from the right files.

## Feature Description

Bouw een `DomainRegistry` die `domains.json` inleest, Python-implementaties per domein/primitief registreert, en een `dispatch(domain, primitive, params)` methode heeft voor echte uitvoering. De registry genereert ook een pydantic-ai `FunctionToolset` zodat een PA-agent de geregistreerde tools kan gebruiken via Gemini function calling. Google Tasks is de eerste echte implementatie achter de registry.

## User Story

As a **PA (persoonlijke assistent) developer**
I want to **register domain implementations behind a central registry and dispatch calls to them**
So that **the ontleder's output (domain + primitive + params) can be executed against real APIs, with the registry abstracting away the implementation details**

## Problem Statement

De ontleder parseert gebruikersvragen naar gestructureerde stappen (domein + primitief + parameters), maar deze worden nog niet uitgevoerd. Er is geen dispatch-laag die ontleder-output vertaalt naar echte API-calls. De `tasks_mcp_server.py` bewijst dat primitieven uitvoerbaar zijn, maar er is geen registry die implementaties beheert en aanroept.

## Solution Statement

Een `DomainRegistry` klasse die:
1. `domains.json` inleest als metadata (hergebruik bestaand `load_registry()` patroon)
2. Python callables registreert per `(domein, primitief)` tuple
3. `dispatch(domain, primitive, params)` aanroept met de juiste implementatie
4. Een pydantic-ai `FunctionToolset` genereert voor alle geregistreerde tools
5. Namespacing via `domein/primitief` (bijv. `Taken/list_tasks`) voorkomt naamconflicten

Google Tasks functies uit `tasks_mcp_server.py` worden als eerste implementatie geregistreerd.

## Feature Metadata

**Feature Type**: New Capability
**Estimated Complexity**: Medium
**Primary Systems Affected**: `domain_registry.py` (nieuw), `ontleder_cli.py` (koppeling), `tasks_mcp_server.py` (hergebruik functies)
**Dependencies**: `pydantic-ai` (FunctionToolset), `google-api-python-client` (Google Tasks API)

## CONTEXT REFERENCES

### Relevant Codebase Files — MUST READ BEFORE IMPLEMENTING

- `ontleder_cli.py` (lines 51-80) — Why: Bevat `load_registry()`, `Domain`, `Primitive` modellen. Hergebruik deze modellen en laadlogica. De registry bouwt voort op deze structuur.
- `ontleder_cli.py` (lines 85-104) — Why: `ParsedStep` en `OntledingResult` — dit is de output die de registry moet consumeren via dispatch.
- `ontleder_cli.py` (lines 38-46) — Why: `USER_CONTEXT` dict — de registry moet context_vars kunnen doorgeven aan implementaties.
- `tasks_mcp_server.py` (lines 14-88) — Why: De 4 Google Tasks functies (`list_tasks`, `create_task`, `complete_task`, `update_task`) die als eerste implementatie achter de registry geregistreerd worden. Let op: `get_service()` en `service()` voor auth/lazy init.
- `domains.json` — Why: Het manifest dat de registry inleest. Structuur: `name`, `description`, `context_vars`, `primitives[]` met `name`, `description`, `parameters[]`.
- `BUILD_CATALOG.json` — Why: Bevat bekende gaps met `api_hint`. Toekomstige stap: registry kan hier implementaties uit genereren.

### New Files to Create

- `domain_registry.py` — DomainRegistry klasse + Google Tasks registratie
- `tests/test_domain_registry.py` — Unit tests voor registry + dispatch

### Relevant Documentation — READ BEFORE IMPLEMENTING

- pydantic-ai FunctionToolset: `FunctionToolset(tools=[fn1, fn2])` of `toolset.add_function(fn, name='...')` — dit is het mechanisme om dynamisch tools te registreren bij een pydantic-ai Agent
- pydantic-ai ToolDefinition: `ToolDefinition(name, description, parameters_json_schema)` — interne representatie, automatisch gegenereerd uit Python functies
- pydantic-ai maakt automatisch Gemini FunctionDeclarations via `_function_declaration_from_tool()` — wij hoeven geen raw declarations te genereren
- Google Tasks API: `service().tasks().list()`, `.insert()`, `.update()`, `.patch()` — al geimplementeerd in `tasks_mcp_server.py`

### Patterns to Follow

**Naming Conventions:**
- snake_case voor functies en variabelen (Python standaard, consistent met codebase)
- PascalCase voor klassen (`DomainRegistry`, `Domain`, `Primitive`)
- Domein-namen zijn PascalCase strings uit `domains.json` (bijv. `"Taken"`, `"Mail"`)

**Error Handling:**
- `KeyError`-achtige errors bij onbekend domein/primitief → custom `DomainNotFoundError`, `PrimitiveNotFoundError`
- Ongeimplementeerde primitieven → `NotImplementedError` met duidelijke melding welk domein/primitief ontbreekt
- Consistent met bestaand patroon: exceptions met informatieve messages, geen silent failures

**Module Structure:**
- Eén bestand per concern: `ontleder_cli.py` = ontleder, `scorer.py` = scoring, `domain_registry.py` = registry + dispatch
- Geen circular imports: registry importeert NIET uit ontleder_cli.py. Gedeelde modellen (`Domain`, `Primitive`) verplaatsen naar registry, ontleder importeert ze daar vandaan.

**Registratie Patroon:**
```python
registry = DomainRegistry.from_json("domains.json")
registry.register("Taken", "list_tasks", tasks.list_tasks)
registry.register("Taken", "create_task", tasks.create_task)
# ...
result = registry.dispatch("Taken", "list_tasks", {"tasklist_id": "@default"})
```

## IMPLEMENTATION PLAN

### Phase 1: Foundation — DomainRegistry klasse

Bouw de kern van `domain_registry.py`:
- `DomainRegistry` klasse die `domains.json` laadt
- Interne mapping `_implementations: dict[tuple[str, str], Callable]`
- `register(domain, primitive, fn)` methode
- `dispatch(domain, primitive, params)` methode
- `is_implemented(domain, primitive)` check
- `list_domains()` en `list_primitives(domain)` voor introspectie

**Ontwerpbeslissingen:**
- Domain/Primitive metadata (naam, beschrijving, parameters) komt uit `domains.json`
- Implementaties worden apart geregistreerd — niet elke primitief hoeft een implementatie te hebben
- `dispatch()` gooit `NotImplementedError` voor ongeregistreerde primitieven
- Modellen `Domain` en `Primitive` worden gedefinieerd in `domain_registry.py` en geimporteerd door `ontleder_cli.py`

### Phase 2: Toolset-generatie

Genereer een pydantic-ai `FunctionToolset` uit geregistreerde implementaties:
- `to_toolset()` methode die een `FunctionToolset` retourneert
- Alleen geregistreerde (geimplementeerde) primitieven worden opgenomen
- Tool-namen worden genamespaced: `Taken__list_tasks` (dubbel underscore, want `/` is niet geldig in functienamen)
- Beschrijvingen komen uit `domains.json`

### Phase 3: Google Tasks implementatie

Hergebruik functies uit `tasks_mcp_server.py`:
- Extraheer de kernfuncties (zonder MCP-decorators) naar losse callables
- Registreer ze bij de DomainRegistry
- Test dispatch met echte Google Tasks API (handmatig, vereist OAuth)

### Phase 4: Koppeling met ontleder

Verbind `OntledingResult` met de registry:
- `execute_plan(registry, ontleding)` functie die alle stappen dispatcht
- Handelt `output_as` / data-flow af: output van stap N → input van stap N+1
- Rapporteert per stap: succes/fout/niet-geimplementeerd

## STEP-BY-STEP TASKS

### Task 1: CREATE `domain_registry.py` — kernklasse

- **IMPLEMENT**: `DomainRegistry` klasse met:
  - `__init__(self, domains: dict[str, Domain])` — neemt geladen domeinen aan
  - `from_json(cls, path, context=None)` — classmethod, hergebruik laadlogica uit `ontleder_cli.py:64-78`
  - `_implementations: dict[tuple[str, str], Callable]` — interne mapping
  - `register(self, domain: str, primitive: str, fn: Callable)` — registreert implementatie, valideert dat domein+primitief bestaan in manifest
  - `dispatch(self, domain: str, primitive: str, params: dict) -> Any` — roept implementatie aan met `**params`
  - `is_implemented(self, domain: str, primitive: str) -> bool`
  - `list_domains(self) -> list[str]`
  - `list_primitives(self, domain: str) -> list[str]`
  - `implementation_coverage(self) -> dict` — per domein: totaal primitieven vs. geimplementeerd
- **IMPORTS**: `json, Path, Callable, Any` + `Domain`, `Primitive` modellen (definieer hier)
- **PATTERN**: Volg `load_registry()` uit `ontleder_cli.py:64-78` voor het laden van `domains.json`
- **GOTCHA**: Verplaats `Domain` en `Primitive` Pydantic modellen naar `domain_registry.py`. Update imports in `ontleder_cli.py`.
- **GOTCHA**: `dispatch()` moet `**params` uitpakken naar keyword arguments — de functies in `tasks_mcp_server.py` gebruiken keyword args, geen dict.
- **VALIDATE**: `python -c "from domain_registry import DomainRegistry; r = DomainRegistry.from_json('domains.json'); print(r.list_domains())"`

### Task 2: UPDATE `ontleder_cli.py` — importeer modellen uit registry

- **IMPLEMENT**: Vervang lokale `Domain` en `Primitive` definities door imports uit `domain_registry`
- **PATTERN**: `from domain_registry import Domain, Primitive, DomainRegistry` — vergelijkbaar met hoe `load_registry` nu al in ontleder_cli staat
- **IMPORTS**: `from domain_registry import Domain, Primitive, load_registry`
- **GOTCHA**: `load_registry()` functie verplaatst naar `domain_registry.py`. In `ontleder_cli.py` wordt deze geimporteerd. Zorg dat de functiesignatuur identiek blijft: `load_registry(path, context) -> dict[str, Domain]`.
- **GOTCHA**: Alle bestaande functionaliteit moet ongewijzigd blijven — ontleder, scorer, batch-modus.
- **VALIDATE**: `python ontleder_cli.py --batch --session test-refactor --model flash-lite && python scorer.py --session test-refactor`

### Task 3: ADD Google Tasks implementatie achter registry

- **IMPLEMENT**: In `domain_registry.py` (of apart bestand `implementations/taken.py` als je wilt, maar voor nu in registry is prima):
  - Importeer `get_service` / `service` uit `tasks_mcp_server.py` (of kopieer de auth-logica)
  - Maak wrapper-functies die de MCP-decorators niet nodig hebben:
    ```python
    def taken_list_tasks(tasklist_id: str = "@default") -> list[dict]: ...
    def taken_create_task(title: str, notes: str = "", due: str = "", tasklist_id: str = "@default") -> dict: ...
    def taken_complete_task(task_id: str, tasklist_id: str = "@default") -> dict: ...
    def taken_update_task(task_id: str, title: str = "", notes: str = "", due: str = "", tasklist_id: str = "@default") -> dict: ...
    ```
  - Registreer alle 4 bij de registry:
    ```python
    registry.register("Taken", "list_tasks", taken_list_tasks)
    ```
- **PATTERN**: Functies uit `tasks_mcp_server.py:40-88` — zelfde logica, zonder `@mcp.tool()` decorator
- **GOTCHA**: `tasks_mcp_server.py` importeert `mcp.server.fastmcp` — als je direct importeert, trek je die dependency mee. Beter: extraheer de pure functies naar een gedeeld module of kopieer de Google Tasks logica.
- **GOTCHA**: Auth vereist `credentials.json` + `token.json`. Als die er niet zijn, moet er een duidelijke foutmelding komen, niet een crash.
- **VALIDATE**: `python -c "from domain_registry import DomainRegistry; r = DomainRegistry.from_json('domains.json'); r.register_taken(); print(r.dispatch('Taken', 'list_tasks', {}))"`

### Task 4: ADD `to_toolset()` — pydantic-ai FunctionToolset generatie

- **IMPLEMENT**: Methode op `DomainRegistry`:
  ```python
  def to_toolset(self) -> FunctionToolset:
      """Genereer een pydantic-ai FunctionToolset van alle geregistreerde implementaties."""
      toolset = FunctionToolset()
      for (domain, primitive), fn in self._implementations.items():
          name = f"{domain}__{primitive}"  # namespace met dubbel underscore
          toolset.add_function(fn, name=name)
      return toolset
  ```
- **IMPORTS**: `from pydantic_ai import FunctionToolset`
- **GOTCHA**: Tool-namen mogen geen `/` bevatten (niet geldig als Python identifier). Gebruik `__` als separator: `Taken__list_tasks`.
- **GOTCHA**: Beschrijvingen moeten uit `domains.json` komen, niet uit de Python docstrings. Gebruik `FunctionToolset.add_function(fn, name=..., description=...)` als dat beschikbaar is, anders `Tool(fn, name=..., description=...)`.
- **VALIDATE**: `python -c "from domain_registry import DomainRegistry; r = DomainRegistry.from_json('domains.json'); r.register_taken(); ts = r.to_toolset(); print([t for t in ts._tools])"`

### Task 5: ADD `execute_plan()` — ontleder-output → dispatch

- **IMPLEMENT**: Functie (in `domain_registry.py` of apart):
  ```python
  def execute_plan(registry: DomainRegistry, ontleding: OntledingResult) -> list[StepResult]:
      """Voer alle stappen uit een OntledingResult uit via de registry."""
      context = {}  # output_as naam → resultaat
      results = []
      for step in ontleding.steps:
          # Vervang parameter-verwijzingen door eerdere resultaten
          resolved_params = {}
          for k, v in step.parameters.items():
              if isinstance(v, str) and v in context:
                  resolved_params[k] = context[v]
              else:
                  resolved_params[k] = v
          try:
              result = registry.dispatch(step.domain, step.primitive, resolved_params)
              if step.output_as:
                  context[step.output_as] = result
              results.append(StepResult(step=step, success=True, result=result))
          except NotImplementedError as e:
              results.append(StepResult(step=step, success=False, error=str(e)))
          except Exception as e:
              results.append(StepResult(step=step, success=False, error=str(e)))
      return results
  ```
- **IMPLEMENT**: `StepResult` Pydantic model:
  ```python
  class StepResult(BaseModel):
      step: ParsedStep
      success: bool
      result: Any = None
      error: str | None = None
  ```
- **IMPORTS**: `OntledingResult`, `ParsedStep` uit `ontleder_cli.py` — of beter: definieer `ParsedStep` en `OntledingResult` ook in een gedeeld bestand. Maar voor nu: circulaire import vermijden door `execute_plan` in `ontleder_cli.py` te plaatsen of door forward references.
- **GOTCHA**: `output_as` data-flow: de ontleder geeft `output_as: "step_1_result"` mee, en een latere stap verwijst met `{"message_id": "step_1_result"}`. De execute_plan moet string-waarden matchen tegen de context-dict.
- **VALIDATE**: Handmatige test met een hardcoded `OntledingResult` voor Taken/list_tasks.

### Task 6: CREATE `tests/test_domain_registry.py` — unit tests

- **IMPLEMENT**: Tests voor:
  1. `DomainRegistry.from_json()` laadt alle 7 domeinen
  2. `register()` + `dispatch()` met een mock-functie
  3. `dispatch()` gooit `NotImplementedError` voor ongeregistreerde primitief
  4. `dispatch()` gooit `KeyError`/`DomainNotFoundError` voor onbekend domein
  5. `register()` weigert onbekend domein/primitief (niet in manifest)
  6. `is_implemented()` geeft correct True/False
  7. `implementation_coverage()` telt correct
  8. `to_toolset()` genereert toolset met juiste namen
  9. `execute_plan()` met data-flow (output_as → parameter-verwijzing)
- **PATTERN**: pytest, geen fixtures nodig behalve een test-`domains.json`
- **GOTCHA**: Tests moeten NIET de echte Google Tasks API aanroepen. Gebruik mock-functies.
- **VALIDATE**: `python -m pytest tests/test_domain_registry.py -v`

## TESTING STRATEGY

### Unit Tests
- `test_domain_registry.py` met pytest
- Mock-functies als implementaties (geen echte API calls)
- Test alle registry-operaties: laden, registreren, dispatchen, coverage
- Test `execute_plan()` data-flow met meerdere stappen

### Integration Tests
- Handmatige test met echte Google Tasks API (vereist OAuth token)
- Batch-run van ontleder om te valideren dat refactor geen regressie veroorzaakt

### Edge Cases
- Dispatch naar ongeregistreerd domein
- Dispatch naar ongeregistreerde primitief in geregistreerd domein
- Register van primitief die niet in manifest staat
- `execute_plan()` met stap die faalt — volgende stappen moeten doorgaan
- `execute_plan()` met data-flow verwijzing naar gefaalde stap
- Lege `OntledingResult` (gap-scenario, geen stappen)

## VALIDATION COMMANDS

### Level 1: Syntax & Style
```bash
ruff check domain_registry.py tests/test_domain_registry.py
```

### Level 2: Unit Tests
```bash
python -m pytest tests/test_domain_registry.py -v
```

### Level 3: Integration Tests
```bash
# Ontleder regressietest — moet zelfde score geven als voor refactor
python ontleder_cli.py --batch --session B-18-registry-refactor --model flash-lite
python scorer.py --session B-18-registry-refactor
```

### Level 4: Manual Validation
```bash
# Registry laden en introspectie
python -c "
from domain_registry import DomainRegistry
r = DomainRegistry.from_json('domains.json')
print('Domeinen:', r.list_domains())
print('Taken primitieven:', r.list_primitives('Taken'))
print('Coverage:', r.implementation_coverage())
"

# Google Tasks dispatch (vereist OAuth token)
python -c "
from domain_registry import DomainRegistry
r = DomainRegistry.from_json('domains.json')
r.register_taken()
print(r.dispatch('Taken', 'list_tasks', {}))
"
```

## ACCEPTANCE CRITERIA

- [x] `DomainRegistry.from_json('domains.json')` laadt alle 7 domeinen correct
- [ ] `register()` + `dispatch()` werkt voor Google Tasks (4 primitieven)
- [ ] `dispatch()` gooit duidelijke errors voor onbekend domein/primitief/ongeimplementeerd
- [ ] `to_toolset()` genereert een werkende pydantic-ai FunctionToolset
- [ ] `execute_plan()` voert meerdere stappen uit met data-flow (output_as → parameter)
- [ ] `ontleder_cli.py` importeert `Domain`/`Primitive` uit `domain_registry.py` — geen duplicatie
- [ ] Bestaande ontleder-functionaliteit is ongewijzigd (batch + scorer geven zelfde resultaat)
- [ ] Ruff check passeert zonder errors
- [ ] Unit tests dekken alle registry-operaties
- [ ] Geen circular imports tussen modules

## COMPLETION CHECKLIST

- [ ] Alle tasks voltooid in volgorde
- [ ] Elke task-validatie geslaagd
- [ ] Alle validatiecommando's uitgevoerd
- [ ] Volledige testsuite passeert (unit + integratie)
- [ ] Geen ruff errors
- [ ] Handmatige test bevestigt werking
- [ ] Acceptance criteria allemaal afgevinkt
- [ ] Code gereviewd op kwaliteit en onderhoudbaarheid

## NOTES

- **Waarom pydantic-ai FunctionToolset i.p.v. raw Gemini FunctionDeclarations?** Pydantic-ai vertaalt automatisch naar Gemini's formaat via `_function_declaration_from_tool()`. We hoeven geen provider-specifieke code te schrijven. Dit houdt de deur open voor andere LLM-providers.
- **Waarom `__` als namespace-separator?** Tool-namen moeten geldige Python identifiers zijn voor pydantic-ai. `/` werkt niet, `.` is verwarrend, `__` is een duidelijke conventie (vergelijkbaar met Django's lookup syntax).
- **Waarom functies kopiëren uit `tasks_mcp_server.py` i.p.v. importeren?** De MCP server importeert `mcp.server.fastmcp` en initialiseert een `FastMCP` instance bij import. Dit is ongewenste overhead als je alleen de functies wilt. Beter: de pure Google Tasks logica (`get_service()` + CRUD functies) naar een gedeeld module verplaatsen, of dupliceren in de registry met een TODO om dit later te refactoren.
- **Circulaire imports:** `domain_registry.py` definieert `Domain`, `Primitive`, `load_registry()`. `ontleder_cli.py` importeert deze. `execute_plan()` heeft `ParsedStep`/`OntledingResult` nodig — deze blijven in `ontleder_cli.py` of worden ook verplaatst. Aanbeveling: houd `ParsedStep`/`OntledingResult` in `ontleder_cli.py` en definieer `execute_plan()` daar ook, zodat het de registry als parameter ontvangt.
- **Incremental approach:** Begin met Task 1-3 (registry + Tasks implementatie). Task 4-5 (toolset + execute_plan) zijn waardevolle vervolgstappen maar niet blokkerend voor de kern-PoC.
