# Handoff: Skills als domein-implementatie — Documenten + Voeding werkend

**Datum:** 2026-04-07
**Branch:** master
**Laatste commit:** 7f458d9 — feat(skills): Voeding domein — calorietracker als tweede Skill-implementatie

---

## Doel

Skills als domein-implementatie bewijzen: een SKILL.md beschrijft hoe een AI een API/library moet gebruiken, en de DomainRegistry dispatcht naar deterministische handlers of AI-gestuurde sub-agents. Twee patronen bewezen: lokale library (pymupdf4llm) en REST API (calorietracker).

---

## Afgerond deze sessie

- [x] **Documenten domein als eerste Skill** — `register_documenten_skill()` in `domain_registry.py`, 4 primitieven (extract_text, extract_tables, summarize_document, find_in_document)
- [x] **Voeding domein als tweede Skill** — `register_voeding_skill()`, 7 primitieven (daily_summary, list_meals, search_food, log_weight, get_weight_logs, get_trends, macro_report)
- [x] **Hybrid dispatch patroon** — deterministische handlers voor eenvoudige operaties (extract_text, alle Voeding-endpoints) + AI sub-agents voor interpretatieve taken (summarize_document, find_in_document)
- [x] **`register_skill()` methode** — registreert SKILL.md pad, `_make_skill_handler()` factory maakt closures per primitief die als gewone callables registreren — `dispatch()` en `execute_plan()` ongewijzigd
- [x] **SKILL.md bestanden** — `.agents/skills/documenten/SKILL.md` (pymupdf4llm) en `.agents/skills/voeding/SKILL.md` (REST API)
- [x] **`--verbose` flag** — `_vlog()` helper toont handler type, API calls, bestandspaden, prompt/result grootte
- [x] **Ontleder herkent Documenten** — SYSTEM_PROMPT regel + domains.json beschrijving bijgewerkt ("plan de stap toch")
- [x] **32 unit tests** — 8 Documenten, 3 Voeding, rest bestaand; allemaal groen
- [x] **60 testvragen** — D1-D5 (Documenten), V1-V5 (Voeding) toegevoegd aan testset.json
- [x] **Live getest** — Documenten (PDF samenvatten, tabellen, zoeken) en Voeding (dagoverzicht, macro's) werken end-to-end

---

## Volgende stappen

- [ ] **Mail domein implementeren** — Gmail API, OAuth al aanwezig. Patroon: `register_mail()` zoals `register_taken()`
- [ ] **Agenda domein implementeren** — Google Calendar API, zelfde auth-infra
- [ ] **B-09a — conditioneel veld** — `condition` in `ParsedStep` voor "Zo ja..." logica
- [ ] **Verkennen: PA genereert implementaties** vanuit `api_hint` in `BUILD_CATALOG.json`
- [ ] **Batch-run op 60 vragen** — score meten met nieuwe domeinen

---

## Sleutelbeslissingen

- **Skills zijn provider-agnostiek**: SKILL.md is documentatie die elke AI kan lezen — geen Anthropic-afhankelijkheid. Werkt met Gemini, Claude, GPT.
- **Hybrid dispatch**: Deterministische handlers voor CRUD/fetch, AI sub-agents alleen voor interpretatieve taken. Houdt kosten laag en snelheid hoog.
- **Closures via `_make_skill_handler()`**: Skills registreren als gewone callables — dispatch() en execute_plan() hoefden niet aangepast.
- **Twee Skill-patronen bewezen**: Lokale library (pymupdf4llm, geen netwerk) en REST API (HTTP calls naar calorietracker). Zelfde registratiemechanisme.

---

## Doodlopende wegen

- **Ontleder herkende Documenten niet**: Bij "analyseer deze PDF" kwamen geen stappen. Opgelost door (1) domains.json beschrijving aan te passen ("plan de stap toch — de runtime lost het pad op"), (2) expliciete regel in SYSTEM_PROMPT.
- **Ruff F541 f-strings**: Drie `f"literal"` zonder variabelen. Fix: `f` prefix verwijderen.

---

## Bestanden

- `domain_registry.py` — uitgebreid: `register_skill()`, `register_documenten_skill()`, `register_voeding_skill()`, `_make_skill_handler()`, verbose logging, 11 skill handlers
- `ontleder_cli.py` — uitgebreid: `--verbose`, documents_dir in USER_CONTEXT, Documenten-regel in SYSTEM_PROMPT
- `domains.json` — 9 domeinen (was 7): Documenten + Voeding toegevoegd
- `tests/test_domain_registry.py` — 32 tests (was 21): Documenten + Voeding Skill tests
- `testset.json` — 60 vragen (was 50): D1-D5, V1-V5
- `.agents/skills/documenten/SKILL.md` — NIEUW: pymupdf4llm Skill beschrijving
- `.agents/skills/voeding/SKILL.md` — NIEUW: calorietracker REST API Skill beschrijving
- `.agents/plans/documenten-skill-domein.md` — NIEUW: implementatieplan
- `pyproject.toml` — pymupdf4llm dependency + pytest pythonpath

---

## Huidige staat

- **Ruff:** schoon
- **Tests:** 32/32 groen
- **Git:** clean (3 ongetrackte test-PDF's in tests/)
- **Ontleder:** 90% op 50 vragen (niet opnieuw gemeten met 60)
- **Uitvoering:** Taken, Documenten, Voeding werkend end-to-end; Mail/Agenda nog niet

---

## Context voor volgende sessie

Skills als domein-implementatie is bewezen met twee patronen (library + REST API). De DomainRegistry groeit organisch: `register_skill()` + deterministische handlers voor eenvoudige operaties, AI sub-agents voor interpretatie. Volgende logische stap is Mail of Agenda implementeren — die gebruiken tooling (hand-coded functies, zoals Taken), geen Skills. Alternatief: batch-run op 60 vragen om regressie te meten.

**Aanbevolen eerste actie:** `python scorer.py --batch --testset testset.json` om de score op 60 vragen te meten met de nieuwe domeinen.

---

## Opgedane kennis (voor nieuwe bijdragers)

### Tooling
- **Package manager:** `uv` (niet pip/poetry)
- **Linting:** `ruff` (geconfigureerd in pyproject.toml)
- **Type-checking:** `pyright` bewust uitgesteld tot codebase complexer wordt
- **Taal:** sessies en documentatie in het Nederlands

### Lessen uit eerdere iteraties

- **Verifier werkt niet als generieke LLM-reviewer.** Twee batches (-5% tot -6% netto). Hetzelfde model kan zijn eigen output niet betrouwbaar reviewen. Code blijft als opt-in (`--verify`), niet aanbevelen.
- **Pro model scoort slechter dan flash-lite op deze taak.** Pro hallucineert vaker, herkent gaps minder goed. Gebruik flash-lite als standaard.
- **Prompt lean houden — elke extra regel kan iets anders breken.** Meerdere keren bewezen: een fix voor vraag X breekt vraag Y. Veranderingen altijd isoleren (één per batch).
- **Expected-correcties zijn soms de juiste fix, niet promptwijzigingen.** Als het model consistent iets anders geeft, onderzoek eerst of het model gelijk heeft.
- **Stabiele baseline is ~90-95%, niet 100%.** Gaps-veld voegt schema-complexiteit toe. Resterende fouten zijn model-variantie of genuinely ambigue primitieven.
- **GapSpec niet in LLM-schema zetten.** LLM produceert alleen `gaps: List[str]`. `enrich_gaps()` converteert daarna deterministisch naar `GapSpec` via `BUILD_CATALOG.json`.
- **Skills zijn provider-agnostiek.** SKILL.md is documentatie die elke AI kan lezen — geen Anthropic- of Claude-afhankelijkheid. De dispatch-laag (pydantic-ai, Gemini, etc.) is inwisselbaar, de Skill zelf niet.
