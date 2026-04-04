# Handoff: Sage Ontleder — domein-uitbreiding, verifier-experiment, 98% baseline

**Datum:** 2026-04-04
**Branch:** geen git repo
**Laatste wijziging:** Batch-11 gescoord (98%), opgeslagen als nieuwe baseline

---

## Doel

Een CLI-tool die gebruikersvragen ontleedt naar domeinen en primitieven als fundament voor gap-detectie in de Sage personal assistant. Zie `functionals.txt` voor de originele probleemomschrijving.

---

## Afgerond deze sessie

- [x] **Newsfeeds-domein** — RSS/Atom via feedparser. Primitieven: `list_feeds`, `get_entries`, `search_entries`, `add_feed`, `remove_feed`. Toegevoegd aan `DOMAINS` in `ontleder_cli.py`.
- [x] **Webscraping-domein** — URL-fetching en extractie. Primitieven: `fetch_url`, `extract_content`, `fetch_multiple_urls`, `search_web`. `search_web` later toegevoegd na Batch-08 (URL-discovery nodig voor NF2).
- [x] **USER_PREFS.md** — YAML-frontmatter bestand met naam, locatie, emailadres, calendar_id, plex_server, plex_bibliotheek, rss_feeds. Wordt geladen in `ontleder_cli.py` via `load_user_prefs()`. `USER_CONTEXT` nu volledig dynamisch.
- [x] **Testset uitgebreid** — van 34 naar 45 vragen. Nieuwe categorieën: Newsfeeds (NF1-3), Webscraping (WS1-3), Multi (X6-X8), Multi-Hard (MH1), Gap (XH1).
- [x] **Ruff geconfigureerd** — `pyproject.toml` met `line-length=120`, `select=["E","F","I"]`, `ignore=["E701"]`.
- [x] **Output-opmaak gefixed** — lege regel vóór de eerste lijn verwijderd, lege regel ná sluitlijn toegevoegd.
- [x] **Verifier gebouwd en getest (B-04)** — twee passes: ontleder + verify-agent. Resultaat: verifier introduceert consequent meer regressions dan verbeteringen (Batch-09: -6%, Batch-10: -5%). Uitgeschakeld als standaard, blijft als `--verify` opt-in.
- [x] **Deterministische domein-consistentiecheck** — na eerste pass: `domains` wordt automatisch gecorrigeerd naar de set domeinen in de stappen.
- [x] **context_used prompt aangescherpt** — expliciete voorbeelden voor alle context-vars zodat ze consequent gerapporteerd worden.
- [x] **B-06 backlog toegevoegd** — prioriteitenlijst van 8 toekomstige domeinen (Taken, Notities, Contacten, Bestanden, Communicatie, Zoeken, Maps, Smart Home).
- [x] **Baseline Batch-11: 98%** — opgeslagen in `baseline_results.json`.

---

## Volgende stappen

- [ ] **B-05 — Gap-detectie output** — `OntledingResult` uitbreiden met `gaps`-veld: lijst van ontbrekende (domein, primitief)-paren + gestructureerd bouwvoorstel. Deterministisch: check known domains/primitives. CLI toont gaps apart en gestructureerd.
- [ ] **B-06 — Extra domeinen** — Zie `backlog.md` voor geprioriteerde lijst. Taken/Todo en Notities zijn meest urgent.
- [ ] **M2 variantie** — "Toon me de laatste 5 mails" scoort wisselend (model voegt soms `read_email` toe). Bewust niet aangepakt — elke fix breekt M3. Gedocumenteerd in testset.

---

## Sleutelbeslissingen

- **Verifier uitgeschakeld als standaard**: Twee batches (09 en 10) toonden consistent dat de verifier meer regressions introduceert dan verbeteringen. Het fundamentele probleem: hetzelfde model (flash-lite) kan zijn eigen output niet betrouwbaar reviewen zonder grondwaarheid. Code blijft aanwezig als `--verify` opt-in voor toekomstig hergebruik.
- **Verifier-prompt lessen**: Fundamentele principes (planner-regel, gap-regel, economieregel) moeten ook in de verify-prompt staan — niet alleen een checklist. Zonder dit hallucineert de verifier workarounds voor gaps (W4: zonsondergang → extract_content) en verwijdert hij planner-stappen (X3: create_event verwijderd omdat datum onbekend).
- **flash-lite boven pro**: Pro scoort slechter op deze taak (79% vs 85% in Batch-01/03) door hallucinatie-neiging. Niet verder nastreven.
- **Lean ontleder-prompt**: Uitgebreide promptregels veroorzaken regressies elders. Economieregel heeft meermaals conflicten veroorzaakt. Huidige prompt is bewust lean gehouden.
- **Newsfeeds vs Webscraping = 2 domeinen**: Verschillende data-structuur, gebruik-intentie en primitieven. In één MCP-server kunnen zitten als namespace, maar conceptueel gescheiden.
- **search_web in Webscraping**: URL-discovery primitief voor gevallen waar de URL niet bekend is. Niet als apart domein — het is een enabler voor scraping.
- **M3 expected aangepast** (Batch-11): reply-tekst staat al in de vraag → `read_email` optioneel. Expected gewijzigd van `[search, read, reply]` naar `[search, reply]`.
- **Domein-consistentiecheck deterministisch**: Niet via LLM maar als post-processing in `ontleed_vraag()`.

---

## Doodlopende wegen

- **Verifier als generieke LLM-reviewer**: Werkt niet. De verifier heeft dezelfde kennisblinde vlekken als de ontleder, maakt subjectieve keuzes (get_current_weather vs get_weather_forecast) en kan het onderscheid planner/executor niet betrouwbaar toepassen. Zie Batch-09 en Batch-10 log.
- **Pro model**: Getest in Batch-03, scoort slechter door hallucinaties. Niet herhalen.
- **Actiestap-regel in ontleder-prompt** (Batch-08): "Actiestappen altijd teruggeven" was te breed — brak M2 (5x read_email voor 'toon mails'). Verwijderd en vervangen door preciezere formulering.

---

## Bestanden

- `ontleder_cli.py` — Hoofdscript: 6 domeinen, Pydantic-AI agent, ontleder, verify-agent (opt-in), logging, batch-modus, model-selectie, domein-consistentiecheck
- `scorer.py` — Scorer: `--session`, `--compare`, `--compare-verify`, `--verified`, `--save`, `--no-detail`
- `testset.json` — 45 testvragen met expected (domains, steps, gaps)
- `USER_PREFS.md` — Gebruikersvoorkeuren in YAML-frontmatter; wordt geladen bij opstarten
- `ontleder_log.jsonl` — Alle batch-runs (JSONL); bij verify-runs ook `was_corrected`, `corrections`, `verified_result`
- `baseline_results.json` — Batch-11 baseline (98%)
- `backlog.md` — Backlog B-01 t/m B-06 met prioriteitenlijst toekomstige domeinen
- `pyproject.toml` — uv project + ruff config
- `.env` — Google API key (GEMINI_API_KEY)

---

## Huidige staat

- **Ontleder:** 98% op testset (Batch-11, flash-lite, 45 vragen)
- **Ruff:** schoon
- **Tests:** geen unit tests — validatie via batch + scorer
- **Modellen:** `flash-lite` (default), `flash` (`gemini-3-flash-preview`), `pro` (`gemini-3.1-pro-preview`)
- **Verifier:** gebouwd, opt-in via `--verify`, niet aanbevolen voor productiegebruik
- **Scorer:** ondersteunt `--compare-verify` voor eerste-pass vs. verified vergelijking

---

## Context voor volgende sessie

De ontleder staat op 98% (Batch-11) over 6 domeinen en 45 testvragen. De infrastructuur is volledig operationeel. De verifier-aanpak (B-04) is getest en uitgeschakeld als standaard — de eerste pass is de betrouwbaarste route.

De logische volgende stap is **B-05: gap-detectie output**. Het `gaps`-veld bestaat al in de testset-expected maar niet in `OntledingResult`. De implementatie is deterministisch: vergelijk gevraagde domeinen/primitieven met de beschikbare `DOMAINS`-dict en genereer een gestructureerd bouwvoorstel voor ontbrekende concepten.

**Aanbevolen eerste actie:** Lees `backlog.md` sectie B-05 en voeg het `gaps`-veld toe aan `OntledingResult` in `ontleder_cli.py`. Begin deterministisch: na de LLM-pass, check of stappen verwijzen naar bekende primitieven en vul `gaps` in op basis van de `explanation`-veld + unknown primitives.
