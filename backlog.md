# Backlog — Sage Ontleder

**Project:** Ontleder CLI — vraag → domeinen + primitieven  
**Doel:** PoC voor een revisie van MyClaw's labeling- en gap-detectie architectuur richting MCP-gebaseerde spokes.  
**Strategisch doel:** De ontleder aantoonbaar maken als fundament voor MyClaw — zodat het MyClaw-team dit kan overnemen en integreren.  
**Huidige staat:** 90% op 50 testvragen (Batch-17, 2026-04-06). 60 vragen totaal (D1-D5 Documenten, V1-V5 Voeding toegevoegd). Baseline opgeslagen in `baseline_results.json`.

---

## Status-legenda
- `[ ]` Open
- `[~]` In uitvoering
- `[x]` Klaar

---

## B-01 — Curated primitieven per domein

**Doel:** Elke primitief dekt een echte gebruiksintentie én is uitvoerbaar via de bijbehorende API.  
**Aanpak:** Vanuit gebruiksvragen redeneren (niet vanuit API-endpoints), dan valideren tegen de API.  
**Domeinen:** Mail (Gmail), Agenda (Google Calendar), Weer, Plex Music.  
**Resultaat:** Bijgewerkte `DOMAINS`-definitie in `ontleder_cli.py`.

- [x] Gmail-primitieven curated — toegevoegd: reply_email, trash_email, mark_email_read, draft_email, archive_email
- [x] Google Calendar-primitieven curated — toegevoegd: list_events, quick_add_event; create_event + update_event krijgen recurrence en reminders parameters (bevestigd door Calendar API)
- [x] Plex Music-primitieven curated — toegevoegd: get_artist_popular_tracks, search_by_genre, get_recently_added (bevestigd door plexapi docs)
- [x] Weer-primitieven — get_current_temperature → get_current_weather; get_hourly_forecast toegevoegd
- [x] context_vars: USER_CONTEXT dict met placeholder-waarden; doorgegeven in prompt zodat agent ze gebruikt als standaard

---

## B-02 — Testset met verwacht resultaat

**Doel:** ~20 testvragen met verwacht antwoord zodat progressie automatisch meetbaar is.  
**Dekking:**
- Enkelvoudig domein, eenvoudig
- Enkelvoudig domein, meerdere stappen
- Multi-domein met data-flow (output stap N → input stap N+1)
- Context-afhankelijk (locatie, mailbox)
- Gap-scenario (domein of primitief bestaat niet)
- Ambigue vraag

**Formaat:** JSON-bestand `testset.json` met per item: `vraag`, `expected_domains`, `expected_steps` (domein + primitief), `has_dataflow`.

- [x] Testset opstellen (30 vragen: 7 Mail, 7 Agenda, 5 Weer, 6 Plex, 5 Multi-domein)
- [x] `testset.json` schrijven — `expected` velden nog leeg, te vullen na eerste batch-run + handmatige beoordeling
- [x] Batch-modus in CLI (`--batch` / `-b`), optioneel eigen testset via `--testset`; logt `question_id` en `category`
- [x] Automatische scorer implementeren (domein-match, primitief-match, stap-count, data-flow aanwezig/afwezig)
- [x] Scorer geeft per vraag een score + totaalscore

---

## B-03 — Baseline meten

**Doel:** Huidige score van de ontleder op de testset vastleggen als nulmeting.  
**Resultaat:** `baseline_results.json` + samenvatting in CLI-output.

- [x] Testrunner bouwen — scorer.py met --session, --compare, --save, --no-detail flags
- [x] Baseline draaien (Batch-01: 85%) en opgeslagen in baseline_results.json
- [x] Iteratief verbeterd naar 100% via primitieven-uitbreiding + prompt-aanscherpingen (Batch-06)

---

## B-04 — Verify-stap

**Doel:** Na eerste ontleding een tweede LLM-pass die de output reviewt op specifieke punten.  
**Checklist voor de verifier:**
1. Ontbreken er stappen? (bijv. change_appointment zonder voorafgaande search)
2. Zijn er overbodige stappen?
3. Kloppen de data-flow verbindingen? (output stap N sluit aan op input stap N+1)
4. Zijn context_vars gebruikt waar nodig?

**Resultaat:** Optioneel gecorrigeerde `OntledingResult` + flag `was_corrected: bool`.

- [x] Verifier-agent bouwen (apart of als tweede pass in dezelfde agent)
- [x] Verify-stap integreren in `ontleder_cli.py` (met optie aan/uit) — `--verify` flag
- [x] Score na verify meten op testset — Batch-09 (-6%), Batch-10 (-5%)
- [x] Vergelijking baseline vs. verify tonen — `--compare-verify` in scorer.py

> **Uitkomst:** Verifier uitgeschakeld als standaard. Hetzelfde model kan zijn eigen output niet betrouwbaar reviewen. Blijft beschikbaar als `--verify` opt-in.

---

## B-05 — Gap-detectie output

**Doel:** Wanneer een gevraagde primitief of domein niet bestaat, dit expliciet benoemen.  
**Resultaat:** `OntledingResult` krijgt een `gaps`-veld met ontbrekende (domein, primitief)-paren + suggestie voor bouwvoorstel.

- [x] `gaps`-veld toevoegen aan `OntledingResult` — `List[str]`, gevuld door LLM via Field description + prompt-toevoeging
- [x] Gap-detectie logica implementeren — LLM-gestuurd: gap-herkenningsregel instruceert het gaps-veld te vullen
- [x] CLI toont gaps apart en gestructureerd — blok met `✗` per gap tussen stappen en uitleg

---

---

## B-06 — Extra domeinen toevoegen

**Doel:** De ontleder uitbreiden met domeinen die relevant zijn voor een volwaardige persoonlijke assistent.  
**Aanpak:** Per domein: primitieven cureren (vanuit gebruiksvragen), toevoegen aan `DOMAINS`, testset uitbreiden.

### Toegevoegd in deze sessie
- [x] **Newsfeeds** — RSS/Atom via feedparser. Primitieven: `list_feeds`, `get_entries`, `search_entries`, `add_feed`, `remove_feed`
- [x] **Webscraping** — URL-fetching en extractie. Primitieven: `fetch_url`, `extract_content`, `fetch_multiple_urls`, `search_web`

### Toegevoegd deze sessie
- [x] **Taken** — Google Tasks. Primitieven: `list_tasks`, `create_task`, `complete_task`, `update_task`. MCP-server gebouwd (standalone validatie), domein in `domains.json`, T1–T5 in testset.

### Nog toe te voegen (geprioriteerd)

| Prioriteit | Domein | Use cases | Tooling |
|---|---|---|---|
| 1 | **Notities** | "sla dit op", "zoek mijn notities over X", "maak een notitie" | Obsidian, Notion, Apple Notes |
| 2 | **Contacten** | "wie is mijn tandarts", "geef me het nummer van X" | Google Contacts |
| 3 | **Bestanden** | "stuur me document X", "zoek presentatie van vorige week" | Google Drive, Dropbox |
| 4 | **Communicatie** | "stuur een Slack-bericht aan Y", "toon Teams-notificaties" | Slack, Teams, Telegram |
| 5 | **Zoeken (web)** | "zoek op het web naar X" — algemene queries | Google Search API, Brave Search |
| 6 | **Maps/Locatie** | "hoe ver is het naar X", "restaurants in de buurt" | Google Maps |
| 7 | **Smart Home** | "doe de lichten uit", "stel thermostaat op 20°" | Home Assistant, Philips Hue |

**Noten:**
- Nieuwe domeinen toevoegen aan `domains.json` — B-08 DomainRegistry bepaalt of ze ook echt uitvoerbaar zijn.
- Contacten zijn nodig voor verrijking van bestaande domeinen ("mail mijn tandarts" werkt nu niet).
- Communicatie (Slack/WhatsApp) is een apart domein van Mail — andere auth, andere primitieven, andere PA-triggers.

---

---

## B-07 — MCP-architectuur: dynamische registry + bouwspec output

**Doel:** De ontleder omzetten van een statisch experiment naar een werkende PoC die aantoonbaar maakt hoe MyClaw's labeling/gap-detectie beter kan met een MCP-gebaseerde architectuur.

**Achtergrond:** Domain = MCP server. Primitief = MCP tool. De `DOMAINS` dict is al een prototype van een MCP capability manifest. De volgende stap is dit werkend maken als fundament voor MyClaw.

### B-07a — Dynamische registry

**Wat:** `DOMAINS` niet langer hardcoded in `ontleder_cli.py` maar geladen uit een extern manifest (`domains.json` of `registry.yaml`).  
**Waarom:** Nieuw domein toevoegen = manifest aanpassen, geen code. Simuleert hoe MyClaw deployed MCP servers zou registreren.  
**Resultaat:** Registry-bestand als single source of truth voor beschikbare MCP servers + tools.

- [x] `domains.json` schrijven met huidige 6 domeinen (structuur: server → tools → parameters)
- [x] `ontleder_cli.py` laadt registry bij opstarten i.p.v. hardcoded `DOMAINS` — via `load_registry()`
- [x] Testset en scorer blijven werken ongewijzigd

### B-07b — Bouwspec output

**Wat:** Per gedetecteerde gap een gestructureerd bouwvoorstel genereren: wat moet er gebouwd worden en hoe?  
**Waarom:** Sluit de cirkel tussen gap-detectie en actie. Dit is de PoC van MyClaw's CCG-vervanging.  
**Resultaat:** Gap-output bevat naast de beschrijving ook: type (nieuwe server vs. uitbreiding bestaande), benodigde tools, parameters, API/library hint.

- [x] `GapSpec` model definiëren: `description`, `build_type` (new_server | extend_server), `target_domain`, `suggested_primitive`, `api_hint`
- [x] Gap-enrichment implementeren: `enrich_gaps()` matcht gap-tekst op `BUILD_CATALOG.json` keywords; inferentie als geen match
- [x] CLI toont bouwspecificatie gestructureerd per gap (type, domein, tool, API)
- [x] `BUILD_CATALOG.json` aangemaakt met 7 bekende gaps: get_sun_times, get_historical_weather, unread_tracking, form_submit, WhatsApp, bulk_mark_read, bulk_delete_filtered
- [x] `gap_specs` opgeslagen in log (JSONL) voor downstream gebruik

---

## B-08 — DomainRegistry + PA-uitvoering (Fase B)

**Doel:** De ontleder koppelen aan echte uitvoering via een `DomainRegistry`. De ontleder blijft de redeneerlaag; de registry is het zenuwstelsel dat ontleding omzet in API-calls.

**Achtergrond:** Na een architectuurdebat (2026-04-06) is de koers bijgesteld. MCP runtime per domein is te zwaar en maakt ons de bottleneck. `domains.json` blijft MCP-stijl manifest (spec), maar de PA communiceert via native Gemini function calling — niet via stdio/JSON-RPC. De `tasks_mcp_server.py` was validatie, geen patroon.

**Drie niveaus van tooling-bouw:**
1. Wij bouwen implementaties handmatig (nu)
2. PA genereert implementaties via `BUILD_CATALOG.json` + `api_hint` (volgende)
3. PA volledig autonoom vanuit gebruikersbeschrijving (einddoel)

### Afgerond

- [x] `domain_registry.py` gebouwd — `Domain`/`Primitive` modellen, `load_registry()`, `DomainRegistry` met `register()`, `dispatch()`, `to_toolset()`, `register_taken()`
- [x] Google Tasks als eerste implementatie achter de registry — 4 primitieven (`list_tasks`, `create_task`, `complete_task`, `update_task`)
- [x] `--execute` flag in CLI — ontleder-output dispatcht naar registry, output getoond per stap
- [x] Data-flow: `output_as` + pad-expressies (`task_list[0].id`) opgelost in `execute_plan()`
- [x] Afhankelijkheidsbewaking: stappen die input nodig hebben van een gefaalde stap worden overgeslagen

### B-10 — Skills als domein-implementatie

**Wat:** Domeinen die niet via hand-coded Python-functies werken maar via een SKILL.md — een beschrijving die elke AI kan lezen om een API/library te bedienen. Twee patronen bewezen: lokale library en REST API.

**Mechanisme:** `register_skill()` registreert SKILL.md pad → `_make_skill_handler()` factory maakt closures per primitief → registreren als gewone callables → `dispatch()` en `execute_plan()` ongewijzigd.

**Hybrid dispatch:** Deterministische handlers voor CRUD/fetch, AI sub-agents (pydantic-ai) alleen voor interpretatieve taken.

- [x] **Documenten** — pymupdf4llm, 4 primitieven (extract_text, extract_tables, summarize_document, find_in_document)
- [x] **Voeding** — calorietracker REST API, 7 primitieven (daily_summary, list_meals, search_food, log_weight, get_weight_logs, get_trends, macro_report)
- [x] **`--verbose` flag** — tracing van skill-dispatch (handler type, API calls, bestandspaden)
- [x] **SKILL.md bestanden** — `.agents/skills/documenten/SKILL.md`, `.agents/skills/voeding/SKILL.md`
- [x] **32 unit tests**, 60 testvragen

### Nog open

- [ ] Verkennen: PA genereert implementaties vanuit `api_hint` in `BUILD_CATALOG.json`

---

## B-09 — Conditionele uitvoering in ontleder-plannen

**Doel:** Stappen kunnen conditioneel zijn: "Zo ja, doe dan X". Nu bevat het ontleder-model geen `if`-logica — alle stappen worden altijd gepland en de runtime voert ze sequentieel uit.

**Probleem:** Een vraag als "Als er een mail is van X, maak dan een taak aan" levert nu altijd een `create_task`-stap op, ook als de `search_emails` niets oplevert. De huidige afhankelijkheidsbewaking (B-08) vangt dit gedeeltelijk op via `output_as`, maar alleen als de ontleder de stappen expliciet koppelt.

**Oplossingsrichtingen:**
1. **Conditioneel veld in `ParsedStep`** — bijv. `condition: "search_results is not empty"`. De runtime evalueert de conditie vóór uitvoering.
2. **Twee-fase executie** — eerste fase voert "fetch"-stappen uit, tweede fase beslist op basis van de resultaten welke actiestappen uitgevoerd worden. Vereist een lichtgewicht redeneerlaag (LLM-call of rule-based).
3. **Agentic loop** — de PA krijgt agency: na elke stap beslist hij zelf wat de volgende stap is op basis van de output. Dit is de volledige overgang van "planner" naar "agent".

**Relatie met architectuur:** Optie 3 sluit aan bij het idee van Skills als domein-implementatie (zie HANDOFF.md). Een agent met `to_toolset()` als beschikbare tools kan conditioneel redeneren zonder dat de ontleder dit expliciet hoeft te plannen.

**Aanbevolen volgorde:** B-09a (conditioneel veld, minimalistische fix) → B-09b (agentic loop als de registry voldoende domeinen dekt).

---

## Notities

- `tasks_mcp_server.py` is gebouwd als standalone validatie — bewijst dat primitieven in `domains.json` echt uitvoerbaar zijn. Niet de runtime-aanpak voor de PA.
- MCP als spec-patroon blijft het verhaal richting MyClaw. MCP als transport is een latere deploymentkeuze.
- De ontleder is een PoC voor MyClaw-revisie. Code en aanpak zijn bedoeld om later aan het MyClaw-team aan te bieden.
