# Backlog — Sage Ontleder

**Project:** Ontleder CLI — vraag → domeinen + primitieven  
**Doel:** Betrouwbare, testbare ontleding als fundament voor gap-detectie in Sage.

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
- [ ] Automatische scorer implementeren (domein-match, primitief-match, stap-count, data-flow aanwezig/afwezig)
- [ ] Scorer geeft per vraag een score + totaalscore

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

- [ ] Verifier-agent bouwen (apart of als tweede pass in dezelfde agent)
- [ ] Verify-stap integreren in `ontleder_cli.py` (met optie aan/uit)
- [ ] Score na verify meten op testset
- [ ] Vergelijking baseline vs. verify tonen

---

## B-05 — Gap-detectie output

**Doel:** Wanneer een gevraagde primitief of domein niet bestaat, dit expliciet benoemen.  
**Resultaat:** `OntledingResult` krijgt een `gaps`-veld met ontbrekende (domein, primitief)-paren + suggestie voor bouwvoorstel.

> _Pas aanpakken na B-04 — verify moet eerst stabiel zijn._

- [ ] `gaps`-veld toevoegen aan `OntledingResult`
- [ ] Gap-detectie logica implementeren (deterministisch: known domains/primitives check)
- [ ] CLI toont gaps apart en gestructureerd

---

---

## B-06 — Extra domeinen toevoegen

**Doel:** De ontleder uitbreiden met domeinen die relevant zijn voor een volwaardige persoonlijke assistent.  
**Aanpak:** Per domein: primitieven cureren (vanuit gebruiksvragen), toevoegen aan `DOMAINS`, testset uitbreiden.

### Toegevoegd in deze sessie
- [x] **Newsfeeds** — RSS/Atom via feedparser. Primitieven: `list_feeds`, `get_entries`, `search_entries`, `add_feed`, `remove_feed`
- [x] **Webscraping** — URL-fetching en extractie. Primitieven: `fetch_url`, `extract_content`, `fetch_multiple_urls`

### Nog toe te voegen (geprioriteerd)

| Prioriteit | Domein | Use cases | Tooling |
|---|---|---|---|
| 1 | **Taken/Todo** | "maak taak aan", "wat staat er op mijn lijst", "markeer X als klaar" | Todoist, Google Tasks, Things |
| 2 | **Notities** | "sla dit op", "zoek mijn notities over X", "maak een notitie" | Obsidian, Notion, Apple Notes |
| 3 | **Contacten** | "wie is mijn tandarts", "geef me het nummer van X" | Google Contacts |
| 4 | **Bestanden** | "stuur me document X", "zoek presentatie van vorige week" | Google Drive, Dropbox |
| 5 | **Communicatie** | "stuur een Slack-bericht aan Y", "toon Teams-notificaties" | Slack, Teams, Telegram |
| 6 | **Zoeken (web)** | "zoek op het web naar X" — algemene queries | Google Search API, Brave Search |
| 7 | **Maps/Locatie** | "hoe ver is het naar X", "restaurants in de buurt" | Google Maps |
| 8 | **Smart Home** | "doe de lichten uit", "stel thermostaat op 20°" | Home Assistant, Philips Hue |

**Noten:**
- Taken + Notities zijn de meest urgente aanvullingen: complementeren Agenda (afspraken vs. actiepunten) en Mail (opvolging).
- Contacten zijn nodig voor verrijking van bestaande domeinen ("mail mijn tandarts" werkt nu niet).
- Communicatie (Slack/WhatsApp) is een apart domein van Mail — andere auth, andere primitieven, andere PA-triggers.

---

## Notities

- Geen echte API-calls in deze fase — alles is simulatie van ontleding.
- Primitieven moeten wel *uitvoerbaar* zijn als we live zouden gaan (parameters kloppen, auth is denkbaar).
- Volgorde is bewust: primitieven → testset → baseline → verify → gap-detectie.
