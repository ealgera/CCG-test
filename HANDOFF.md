# Handoff: Sage Ontleder — B-05/B-07 klaar, 95% baseline, PoC richting MyClaw

**Datum:** 2026-04-05
**Branch:** master
**Laatste commit:** 75da2df (uncommitted changes aanwezig — zie Files Changed)

---

## Doel

Een CLI-tool die gebruikersvragen ontleedt naar MCP-domeinen en -primitieven, gaps detecteert, en per gap een gestructureerd bouwvoorstel genereert. **Strategisch doel:** PoC voor revisie van MyClaw's labeling/gap-detectie richting MCP-architectuur — aantonen aan het MyClaw-team dat fine-grained primitieven en een dynamische registry een betere basis zijn dan de huidige coarse labels.

Domain = MCP server. Primitief = MCP tool. De ontleder is het validatie-experiment voor die stelling.

---

## Afgerond deze sessie

- [x] **B-05 — Gap-detectie output** — `gaps: List[str]` toegevoegd aan `OntledingResult`. LLM vult dit in via Field description + één extra zin in gap-herkenningsregel. CLI toont gaps als apart blok.
- [x] **B-07a — Dynamische registry** — `domains.json` aangemaakt als MCP capability manifest. `DOMAINS`-dict (382 regels hardcode) vervangen door `load_registry()`. Nieuw domein = manifest aanpassen, geen Python.
- [x] **B-07b — Bouwspec output** — `GapSpec` model + `enrich_gaps()` + `BUILD_CATALOG.json`. Per gap: build_type (extend_server/new_server), target_domain, suggested_primitive, api_hint. Gap_specs opgeslagen in JSONL-log.
- [x] **Baseline Batch-16: 95%** — opgeslagen in `baseline_results.json`. Vorige stabiele baseline was 90% (Batch-15).
- [x] **Strategische positionering** — Ontleder is PoC voor MyClaw-revisie. Relatie gedocumenteerd: ontleder's DOMAINS ↔ MyClaw's CapabilityLabel, gaps ↔ GapResult, bouwspec ↔ CCG-vervanging.
- [x] **get_entries beschrijving aangescherpt** — "nieuws over onderwerp X" verwijderd, zodat model `search_entries` kiest voor keyword-zoekopdrachten.
- [x] **NF1/X6 expected bijgewerkt** — notes gecorrigeerd na primitief-analyse.

---

## Volgende stappen

- [ ] **B-06 — Extra domeinen via manifest** — Voeg Taken/Todo en Notities toe aan `domains.json`. Geen Python-code: manifest uitbreiden, testset uitbreiden, baseline meten. Taken en Notities zijn meest urgent (complementeren Agenda en Mail).
- [ ] **B-06 — Verdere domeinen** — Contacten (3), Bestanden (4), Communicatie/WhatsApp (5) — zie prioriteitenlijst in `backlog.md`.
- [ ] **MyClaw-presentatie voorbereiding** — Op een gegeven moment: beschrijf hoe de ontleder-aanpak de MyClaw-architectuur verbetert. Sleuteldocument: vergelijking DOMAINS↔CapabilityLabel, enrich_gaps↔detect_gap(), domains.json↔PRIMITIVE_MAP.

---

## Sleutelbeslissingen

- **GapSpec niet in LLM-schema**: Schema-complexiteit in `OntledingResult` veroorzaakte eerder regressies (B-05, Batch-12/13 daalden naar 90%). GapSpec wordt deterministisch gegenereerd ná de LLM-pass via `enrich_gaps()`. LLM produceert alleen `gaps: List[str]`.
- **Dynamische registry als manifest**: `domains.json` is bewust gestructureerd als MCP capability manifest (server → tools → parameters), niet als Python-dataclass. Dit demonstreert het patroon voor MyClaw.
- **BUILD_CATALOG.json als apart bestand**: Bouwspecificaties voor bekende gaps staan los van de ontleder-logica. Uitbreidbaar zonder code.
- **Stabiele baseline ~90-95%**: 100% is niet haalbaar door model variance en ambigue primitieven (get_entries vs search_entries). Bewust geaccepteerd. Prompt niet verder aanscherpen — elke extra regel breekt iets anders.
- **Verifier uitgeschakeld als standaard**: Twee batches (09/10) toonden -5 tot -6% netto effect. Blijft als `--verify` opt-in.
- **MyClaw niet vervangen maar verbeteren**: De ontleder vervangt MyClaw niet als component — de methodiek (fine-grained primitieven + dynamische registry + gestructureerde gap-output) is wat overgenomen kan worden.

---

## Doodlopende wegen

- **Verifier als generieke LLM-reviewer**: Werkt niet — hetzelfde model kan zijn eigen output niet betrouwbaar reviewen. Zie Batch-09/10.
- **Pro model**: Scoort slechter dan flash-lite door hallucinaties (79% vs 85%, Batch-01/03).
- **GapSpec in OntledingResult als LLM-output**: Verhoogt schema-complexiteit → regressies. Post-processing is de correcte aanpak.
- **NF1/X6 expected omzetten naar get_entries**: Geprobeerd in Batch-14, model switcht dan naar search_entries. De primitieven zijn te gelijkwaardig voor consistent model-gedrag. Huidige expected = search_entries, model kiest wisselend. Geaccepteerde variantie.
- **MyClaw volledig vervangen door ontleder**: Ontleder mist routing, buildability-assessment en dynamische deployment-check. Waarde zit in methodiek + manifest-patroon, niet in code als drop-in vervanging.

---

## Bestanden

- `ontleder_cli.py` — Hoofdscript: load_registry(), OntledingResult met gaps, GapSpec, enrich_gaps(), agent, verifier (opt-in), batch/interactief
- `domains.json` — **NIEUW**: MCP capability manifest, 6 domeinen, 35 primitieven
- `BUILD_CATALOG.json` — **NIEUW**: 7 bekende gaps met bouwspec (get_sun_times, get_historical_weather, unread_tracking, form_submit, whatsapp, bulk_mark_read, bulk_delete_filtered)
- `scorer.py` — Scorer: `--session`, `--compare`, `--compare-verify`, `--verified`, `--save`, `--no-detail`
- `testset.json` — 45 testvragen met expected (domains, steps, gaps)
- `backlog.md` — Volledig bijgewerkte backlog met B-01 t/m B-07
- `baseline_results.json` — Batch-16 baseline (95%)
- `USER_PREFS.md` — Gebruikersvoorkeuren YAML-frontmatter
- `ontleder_log.jsonl` — Alle batch-runs; gap_specs opgeslagen als gestructureerde JSON
- `pyproject.toml` — uv project + ruff config
- `.env` — Google API key (GEMINI_API_KEY)

---

## Huidige staat

- **Ontleder:** 95% op testset (Batch-16, flash-lite, 45 vragen)
- **Ruff:** schoon
- **Tests:** geen unit tests — validatie via batch + scorer
- **Modellen:** `flash-lite` (default), `flash`, `pro`
- **Verifier:** gebouwd, opt-in via `--verify`, niet aanbevolen
- **Git:** uncommitted changes (ontleder_cli.py, domains.json, BUILD_CATALOG.json, testset.json, backlog.md, baseline_results.json)

---

## Context voor volgende sessie

De ontleder staat op 95% (Batch-16) en demonstreert nu de volledige PoC-keten: vraag → ontleding → gap → bouwspec (met API-hint en build_type). De architectuur is MCP-ready: `domains.json` als manifest, `BUILD_CATALOG.json` als bouwcatalogus, `enrich_gaps()` als deterministisch verrijkingsproces.

De logische volgende stap is **B-06**: Taken/Todo en Notities als nieuwe domeinen toevoegen via het manifest. Dit demonstreert concreet dat het systeem zich uitbreid zonder code-aanpassingen aan `ontleder_cli.py`.

**Aanbevolen eerste actie:** Lees `backlog.md` sectie B-06 en `domains.json` voor de structuur. Voeg het Taken/Todo-domein toe aan `domains.json` met primitieven als `list_tasks`, `create_task`, `complete_task`, `search_tasks`. Voeg 3-5 testvragen toe aan `testset.json`. Draai een batch en meet de score.
