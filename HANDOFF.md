# Handoff: Sage Ontleder — Architectuurkoers bijgesteld, Fase B = DomainRegistry

**Datum:** 2026-04-06
**Branch:** master
**Laatste commit:** 314c4dc — feat(taken): standalone Google Tasks MCP server + Taken domein (B-06/Fase A)

---

## Doel

Een persoonlijke assistent (PA) bouwen die gebruikersvragen ontleedt naar domeinen en primitieven (ontleder), en die primitieven ook echt uitvoert via een DomainRegistry + dispatch-laag. Strategisch doel: PoC voor MyClaw-revisie richting MCP-gebaseerde architectuur.

---

## Afgerond deze sessie

- [x] **Google Tasks MCP server (standalone)** — `tasks_mcp_server.py` gebouwd met FastMCP, 4 tools (list_tasks, create_task, complete_task, update_task), OAuth 2.0 auth. Getest via MCP Inspector: list en create werken tegen echte Google Tasks API.
- [x] **Taken domein toegevoegd** — `domains.json` uitgebreid naar 7 domeinen, `testset.json` naar 50 vragen (T1–T5), Batch-17: 90% overall, Taken 87%.
- [x] **Architectuurdebat gevoerd** — `/debate` met 4 rollen in 2 rondes over MCP runtime vs. manifest-only. Uitkomst: zie Sleutelbeslissingen.
- [x] **Koers bijgesteld** — Van "MCP runtime per domein" naar "manifest-only + DomainRegistry + native tool calling".

---

## Volgende stappen

- [ ] **Fase B — DomainRegistry bouwen** — Leest `domains.json`, genereert Gemini function declarations per domein, dispatcht "domein/primitief" aanroepen naar Python-implementaties. Domein als namespace (voorkomt naamconflicten). Startpunt: nieuw bestand `domain_registry.py`.
- [ ] **Eerste implementatie achter registry** — Google Tasks als eerste echte implementatie: `tasks_mcp_server.py` functies hergebruiken, nu aangeroepen via de registry i.p.v. standalone.
- [ ] **Ontleder koppelen aan registry** — Ontleder-output (domein + primitief + params) doorgeven aan registry voor echte uitvoering. Dit sluit de PoC-keten: vraag → ontleding → uitvoering.
- [ ] **BUILD_CATALOG.json als bouwblauwdruk** — Verkennen of de PA (stap 2 van 3) implementaties kan genereren vanuit `api_hint` in de catalog, zodat niet alles handmatig gebouwd hoeft te worden.

---

## Sleutelbeslissingen

- **MCP als spec, niet als runtime**: `domains.json` blijft MCP-stijl manifest (server → tools → parameters). Maar de PA communiceert niet via stdio/JSON-RPC met MCP-servers. Reden: te veel overhead, wij als bottleneck, PA heeft geen agency. MCP transport is een latere deploymentkeuze — de DomainRegistry abstraheert dit.

- **DomainRegistry als interface-grens**: Implementaties (Python-functies, MCP-server wrappers, REST-calls) zijn achter de registry vervangbaar. De PA roept altijd `registry["Mail"]["search_emails"]` aan — ongeacht wat er achter zit. Dit houdt de deur open voor MCP-inplugbaarheid zonder er nu aan vast te zitten.

- **tasks_mcp_server.py = validatie, niet patroon**: De server bewees dat `domains.json`-primitieven echt uitvoerbaar zijn tegen de Google Tasks API. Dat was de waarde. Maar handmatig per domein een MCP-server bouwen is geen schaalbaar patroon.

- **Drie niveaus van tooling-bouw**: (1) wij handmatig — nu; (2) PA genereert implementatie via `BUILD_CATALOG.json` + `api_hint` — volgende fase; (3) PA volledig autonoom vanuit gebruikersbeschrijving — einddoel. We zitten nu tussen 1 en 2.

- **"PA bouwt zelf domeinen" vereist orchestratie-laag**: Dit is nog niet realistisch zonder een agent die kan plannen, coderen en valideren. DomainRegistry is de voorwaarde, niet het eindpunt.

---

## Doodlopende wegen

- **MCP runtime per domein als PA-architectuur**: Elke domein een actieve MCP-server = wij bouwen alles handmatig, PA heeft geen agency, resource-overhead zonder meerwaarde in PoC-fase. Bewust afgewezen na debat.
- **Ontleder direct koppelen aan MCP-servers**: Slaat de DomainRegistry-laag over. Maakt transport onvervangbaar en PA afhankelijk van serverinfrastructuur.

---

## Bestanden

- `tasks_mcp_server.py` — **NIEUW**: standalone MCP server voor Google Tasks (validatie, niet PA-runtime)
- `domains.json` — 7 domeinen (Taken toegevoegd), MCP-stijl manifest, blijft single source of truth
- `testset.json` — 50 vragen (T1–T5 Taken toegevoegd)
- `BUILD_CATALOG.json` — 7 bekende gaps met bouwspec + api_hint (blauwdruk voor Fase B stap 2)
- `ontleder_cli.py` — Ontleder ongewijzigd, simuleert nog steeds
- `scorer.py` — Scorer ongewijzigd
- `credentials.json` / `token.json` — Google OAuth voor Tasks (in .gitignore)
- `.agents/plans/google-tasks-mcp-server.md` — Implementatieplan Fase A (afgerond)

---

## Huidige staat

- **Ontleder:** 90% op 50 vragen (Batch-17, flash-lite) — lichte daling door 5 nieuwe Taken-vragen + model-variantie, geen regressie op bestaande vragen
- **Ruff:** schoon
- **Git:** clean, alles gecommit
- **MCP server:** werkend standalone, niet gekoppeld aan ontleder

---

## Openstaand idee: Skills als domein-implementatie

Aan het einde van deze sessie is een nieuw architectuuridee opgedoken dat verder uitgewerkt verdient te worden in een volgende sessie.

**Het idee:** Als AI Skills universeel worden ondersteund (provider-agnostisch), zou een Skill de gecodeerde implementatie achter een domein kunnen *vervangen*. In plaats van Python-functies per primitief, delegeert de DomainRegistry naar een domein-Skill.

```
Nu (gepland):    Ontleder → "Taken/list_tasks" → DomainRegistry → Python-functie → API
Met Skills:      Ontleder → "Taken/list_tasks" → DomainRegistry → Tasks Skill → API
```

Een Skill op *domein-niveau* bevat: API-documentatie, auth-patronen, alle primitieven + hun gedrag. De PA delegeert het hele domein aan de Skill — geen handmatige implementatie per primitief.

**Wat dit betekent voor domein-uitbreiding:**
1. Primitieven definiëren in `domains.json` (blijft)
2. Een Skill schrijven met domein-kennis + API-documentatie
3. Skill registreren in de DomainRegistry

**Kanttekening:** Voor simpele CRUD-operaties is gecodeerde tooling betrouwbaarder (deterministisch, sneller). Skills schitteren bij complexere workflows. De twee sluiten elkaar niet uit — een domein kan beginnen als Skill en later als de PA volwasssen wordt omgezet naar deterministische code, via hetzelfde registry-patroon.

**Verband met "PA bouwt eigen domeinen":** Dit is mogelijk het antwoord op dat einddoel — niet via gegenereerde code, maar via een Skill die de PA zelf kan samenstellen vanuit `domains.json` + `BUILD_CATALOG.json`.

---

## Context voor volgende sessie

De koers is fundamenteel bijgesteld: niet meer "MCP server per domein bouwen", maar een `DomainRegistry` die `domains.json` leest en Gemini function declarations genereert. De ontleder (hersenen) en de registry (zenuwstelsel) moeten verbonden worden. Google Tasks is het eerste domein met een werkende implementatie (`tasks_mcp_server.py`) — die functies kunnen direct hergebruikt worden achter de registry.

**Aanbevolen eerste actie:** Lees `domains.json` en `tasks_mcp_server.py`. Bouw `domain_registry.py`: een klasse die `domains.json` inleest, per domein Gemini-compatible tool definitions genereert (`to_function_declarations()`), en een `dispatch(domain, primitive, params)` methode heeft die naar een Python-functie dispatcht. Registreer de 4 Google Tasks-functies als eerste implementatie.
