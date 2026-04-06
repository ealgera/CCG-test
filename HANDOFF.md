# Handoff: Sage Ontleder — B-08 DomainRegistry gebouwd, uitvoering werkend

**Datum:** 2026-04-06
**Branch:** master
**Laatste commit:** 3955305 — feat(registry): DomainRegistry + execute_plan — ontleder gekoppeld aan uitvoering (B-08)

---

## Doel

Een persoonlijke assistent (PA) bouwen die gebruikersvragen ontleedt naar domeinen/primitieven én die primitieven uitvoert via een `DomainRegistry`. Strategisch doel: PoC voor MyClaw-revisie richting MCP-gebaseerde architectuur.

---

## Afgerond deze sessie

- [x] **`domain_registry.py` gebouwd** — `DomainRegistry` laadt `domains.json`, registreert Python-callables per `(domein, primitief)`, dispatcht via `dispatch()`, genereert pydantic-ai `FunctionToolset` via `to_toolset()`
- [x] **Google Tasks als eerste implementatie** — `register_taken()` registreert 4 primitieven; auth-logica gekopieerd uit `tasks_mcp_server.py` (geen MCP-decorator overhead)
- [x] **`--execute` flag in CLI** — na elke ontleding worden stappen daadwerkelijk uitgevoerd en output getoond
- [x] **`execute_plan()` met data-flow** — `output_as` + pad-expressies (`task_list[0].id`) worden opgelost; `_resolve_ref()` + `_navigate_path()` helpers
- [x] **Afhankelijkheidsbewaking** — stappen die input nodig hebben van een gefaalde stap worden overgeslagen
- [x] **`depends_on` veld in `ParsedStep`** — expliciete conditionele afhankelijkheden voor "Zo ja..." vragen; prompt uitgebreid
- [x] **`Domain`/`Primitive` modellen verplaatst** naar `domain_registry.py`; `ontleder_cli.py` importeert ze daar vandaan
- [x] **`domains.json` Taken gecorrigeerd** — beschrijving verduidelijkt (geen tijdstip, `YYYY-MM-DD`), `tasklist_id` als context_var met `@default`
- [x] **`_to_api_due()` helper** — zet `YYYY-MM-DD` automatisch om naar RFC 3339 voor de API
- [x] **21 unit tests** in `tests/test_domain_registry.py` — alle groen
- [x] **B-09 gedocumenteerd** in backlog — conditionele uitvoering als long-term item

---

## Volgende stappen

- [ ] **Meer domeinen implementeren achter registry** — voor de hand liggend: Gmail (`Mail`) en Google Calendar (`Agenda`), zie `domains.json` en `BUILD_CATALOG.json`. Patroon: zelfde als `register_taken()` in `domain_registry.py`.
- [ ] **B-09a — conditioneel veld** — `condition`-veld in `ParsedStep` zodat runtime een stap kan overslaan op basis van de output van een eerdere stap (niet alleen via `depends_on` op naam).
- [ ] **Verkennen: PA genereert implementaties** vanuit `api_hint` in `BUILD_CATALOG.json` — stap 2 van "drie niveaus tooling-bouw".

---

## Sleutelbeslissingen

- **pydantic-ai `FunctionToolset` i.p.v. raw Gemini FunctionDeclarations**: pydantic-ai vertaalt automatisch; provider-agnostisch. Tool-namen: `Domein__primitief` (dubbel underscore, geen `/`).
- **`Domain`/`Primitive` modellen in `domain_registry.py`**: voorkomt circular imports. `ontleder_cli.py` importeert ze vandaar.
- **`execute_plan()` in `ontleder_cli.py`**: heeft `ParsedStep`/`OntledingResult` nodig; die blijven in `ontleder_cli.py`. Geen circular import.
- **Google Tasks functies gekopieerd, niet geïmporteerd uit `tasks_mcp_server.py`**: die importeert `mcp.server.fastmcp` en initialiseert een `FastMCP` bij import — ongewenste overhead. TODO: later naar gedeeld auth-module.
- **`depends_on` voor conditionele stappen**: stappen die "Zo ja..." logica uitdrukken verwijzen expliciet naar de `output_as` naam van de voorwaardestap, ook als de parameters er niet naar verwijzen.

---

## Doodlopende wegen

- **`tasklist_id: 'primary'`** — `primary` is Google Calendar, niet Tasks. Opgelost via context_var `@default`.
- **`task_id: 'task_list[0].id'` als letterlijke string** — execute_plan deed alleen exacte string-matching. Opgelost via `_resolve_ref()` + `_navigate_path()`.
- **create_task uitvoeren ook als search_emails faalde** — `depends_on` was leeg als params hardcoded waren. Opgelost via `depends_on` veld + prompt-uitbreiding.

---

## Bestanden

- `domain_registry.py` — **NIEUW**: DomainRegistry, Domain/Primitive modellen, load_registry(), Google Tasks implementaties
- `ontleder_cli.py` — uitgebreid: imports uit domain_registry, StepResult, execute_plan, depends_on in ParsedStep, --execute flag, print_execution
- `domains.json` — Taken domein gecorrigeerd (beschrijving, due-formaat, tasklist_id context_var)
- `tests/test_domain_registry.py` — **NIEUW**: 21 unit tests
- `backlog.md` — B-08 afgevinkt, B-09 conditionele uitvoering toegevoegd
- `.agents/plans/domain-registry.md` — implementatieplan B-08

---

## Huidige staat

- **Ruff:** schoon
- **Tests:** 21/21 groen
- **Git:** clean, alles gecommit
- **Ontleder:** 90% op 50 vragen (ongewijzigd — geen regressie door refactor)
- **Uitvoering:** Google Tasks werkend (`list_tasks`, `create_task`, `complete_task`, `update_task`); Mail/Agenda/overige domeinen nog niet geïmplementeerd

---

## Context voor volgende sessie

De PoC-keten is gesloten: vraag → ontleding → dispatch → echte API-call. Google Tasks werkt end-to-end. De volgende logische stap is meer domeinen implementeren achter de registry — Gmail en Google Calendar zijn voor de hand liggend (OAuth-infrastructuur is al aanwezig). Het patroon staat: kopieer de auth-logica, schrijf pure functies zonder MCP-decorators, registreer via een `register_X()` methode.

**Aanbevolen eerste actie:** Lees `domain_registry.py` (register_taken + Google Tasks functies) als patroon, en `domains.json` voor de Mail-primitieven. Bouw `register_mail()` met Gmail API — OAuth scope: `https://www.googleapis.com/auth/gmail.modify`.
