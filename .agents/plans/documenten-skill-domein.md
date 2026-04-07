# Feature: Documenten als eerste Skill-gebaseerd domein

Het volgende plan moet volledig zijn, maar valideer documentatie, codebase-patronen en taaksanity voordat je implementeert.
Let op bestaande naamgeving van utils, types en modellen. Importeer vanuit de juiste bestanden.

## Feature Description

Een nieuw domein **Documenten** toevoegen aan de Sage PA, geïmplementeerd als **Skill** in plaats van als gecodeerde Python-functies. Dit is het eerste domein dat niet via `register()` + Python-callables werkt, maar via een `SKILL.md` die de AI-agent leest en interpreteert om pymupdf4llm API-calls uit te voeren.

Het verschil met Tasks (gecodeerde tooling):
- **Tasks:** `DomainRegistry → register("Taken", "list_tasks", python_fn)` → deterministische functie-call
- **Documenten:** `DomainRegistry → dispatch("Documenten", "extract_text", params)` → leest `SKILL.md` → AI voert pymupdf4llm code uit

## User Story

Als gebruiker van de Sage PA
wil ik vragen stellen over PDF-documenten ("wat staat er in dit document?", "vat dit PDF samen", "welke tabellen zitten in dit bestand?")
zodat de PA documenten kan verwerken en interpreteren zonder dat ik zelf tools moet gebruiken.

## Problem Statement

De PA kan alleen domeinen bedienen waarvoor handmatige Python-implementaties bestaan (nu: alleen Google Tasks). Het toevoegen van elk nieuw domein vereist het schrijven van Python-functies, auth-logica, en registratie. Dit schaalt niet.

De Skill-aanpak lost dit op: een SKILL.md beschrijft hoe een domein werkt, en de AI voert het uit. Geen handmatige code per primitief nodig.

## Solution Statement

1. Een `SKILL.md` schrijven voor het Documenten-domein met pymupdf4llm API-instructies
2. Een generiek Skill-dispatch mechanisme toevoegen aan `DomainRegistry` dat een pydantic-ai sub-agent aanroept met de SKILL.md als context
3. Het Documenten-domein toevoegen aan `domains.json`
4. Testen via `--execute` flag

## Feature Metadata

**Feature Type**: New Capability (nieuw domein + nieuw dispatch-mechanisme)
**Estimated Complexity**: Medium-High
**Primary Systems Affected**: `domain_registry.py`, `domains.json`, `ontleder_cli.py`, `.agents/skills/`
**Dependencies**: `pymupdf4llm` (nieuw), `pymupdf` (nieuw), `pydantic-ai` (bestaand)

---

## CONTEXT REFERENCES

### Relevant Codebase Files — LEES DEZE VOOR IMPLEMENTATIE

- `domain_registry.py` (hele bestand) — **Cruciaal**: bevat `DomainRegistry`, `register()`, `dispatch()`, `to_toolset()`, en het `register_taken()` patroon. Het Skill-mechanisme moet hier naast de bestaande callable-registratie werken.
- `domain_registry.py` (regels 82-116) — `register()` en `dispatch()`: het huidige patroon is `Callable`-gebaseerd. Het Skill-dispatch moet een alternatief pad bieden.
- `domain_registry.py` (regels 68-74) — `__init__`: `_implementations: dict[tuple[str, str], Callable]` — Skills hebben een apart registratiemechanisme nodig, bijv. `_skills: dict[str, Path]`.
- `ontleder_cli.py` (regels 640-645) — `main()`: hier wordt de registry geïnitialiseerd en `register_taken()` aangeroepen. `register_documenten_skill()` moet hier ook.
- `ontleder_cli.py` (regels 151-195) — `execute_plan()`: dispatcht via `registry.dispatch()`. Moet ongewijzigd werken als `dispatch()` intern Skill-calls ondersteunt.
- `domains.json` — Manifest met alle 7 domeinen. Documenten wordt hier toegevoegd.
- `tests/test_domain_registry.py` — 21 bestaande tests. Nieuwe tests voor Skill-dispatch moeten hetzelfde patroon volgen (fixtures, mock, geen echte API-calls).
- `testset.json` — 50 testvragen. Documenten-vragen (D1-D5) worden toegevoegd.

### New Files to Create

- `.agents/skills/documenten/SKILL.md` — Skill-beschrijving: API-mapping, parameters, voorbeeldcode
- Geen nieuwe Python-modules nodig — alles past in `domain_registry.py`

### Relevant Documentation — LEES VOOR IMPLEMENTATIE

- [pymupdf4llm API — to_markdown](https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/api.html)
  - Parameters: `doc`, `pages`, `page_chunks`, `embed_images`, `write_images`, `ocr_language`, `force_ocr`
  - Returns: `str` (markdown) of `list[dict]` (page chunks met metadata)
  - Why: Dit is de primaire API die de Skill beschrijft

- [PyMuPDF — find_tables](https://pymupdf.readthedocs.io/en/latest/page.html#Page.find_tables)
  - `page.find_tables()` → `TableFinder` met `.tables` lijst
  - `table.extract()` → lijst van rijen, `table.to_pandas()` → DataFrame
  - Why: Voor de `extract_tables` primitief

- [PyMuPDF — get_text](https://pymupdf.readthedocs.io/en/latest/page.html#Page.get_text)
  - `page.get_text("text")`, `page.get_text("json")`, `page.get_text("html")`
  - Why: Alternatieve extractiemethoden die de Skill kan beschrijven

### Patterns to Follow

**Domein-registratie in domains.json:**
```json
"Documenten": {
  "name": "Documenten",
  "description": "...",
  "context_vars": ["documents_dir"],
  "primitives": [...]
}
```

**Naamconventies:**
- Domeinnamen: PascalCase in het Nederlands (`Taken`, `Documenten`)
- Primitieven: snake_case in het Engels (`extract_text`, `list_documents`)
- Test-IDs: prefix per domein (`D1`, `D2`, ...) — volgend op bestaande T1-T5

**Error handling:**
- `DomainNotFoundError`, `PrimitiveNotFoundError` — bestaand
- `NotImplementedError` — bestaand, voor ongeregistreerde primitieven
- Skill-fouten: vangt `dispatch()` op als `Exception`, `execute_plan()` zet ze in `StepResult.error`

**Test-patroon:**
```python
@pytest.fixture
def registry_with_mock(registry):
    # Registreer mock-implementaties
    registry.register("Domein", "primitief", mock_fn)
    return registry
```

---

## IMPLEMENTATION PLAN

### Fase 1: Foundation — SKILL.md + pymupdf4llm dependency

Schrijf de SKILL.md en installeer de dependency. De SKILL.md is het hart van het nieuwe mechanisme: het vertaalt primitieven naar API-calls zodat een AI-agent ze kan uitvoeren.

**Tasks:**
- Installeer `pymupdf4llm` als dependency
- Schrijf `.agents/skills/documenten/SKILL.md` met volledige API-mapping

### Fase 2: Domain Registry uitbreiden — Skill-dispatch

Breid `DomainRegistry` uit met een mechanisme om Skills te registreren en dispatchen. Bij een Skill-dispatch: lees de SKILL.md, construeer een pydantic-ai sub-agent met de skill-instructies als system prompt, en laat die de juiste pymupdf4llm call uitvoeren.

**Tasks:**
- Voeg `_skills` dict en `register_skill()` methode toe aan `DomainRegistry`
- Pas `dispatch()` aan: als primitief een Skill is, dispatch via sub-agent
- Schrijf een `_skill_dispatch()` helper die de SKILL.md leest en een pydantic-ai agent aanstuurt

### Fase 3: Domein registreren

Voeg het Documenten-domein toe aan `domains.json` en registreer de skill in `ontleder_cli.py`.

**Tasks:**
- Voeg Documenten toe aan `domains.json`
- Voeg `register_documenten_skill()` toe in `domain_registry.py`
- Roep `register_documenten_skill()` aan in `ontleder_cli.py` `main()`

### Fase 4: Testing & Validatie

Test het hele pad: ontleding → dispatch → Skill-agent → pymupdf4llm output.

**Tasks:**
- Unit tests voor Skill-registratie en dispatch (mock, geen echte PDF)
- Testvragen D1-D5 toevoegen aan `testset.json`
- Handmatig testen via `--execute` met een echte PDF

---

## STEP-BY-STEP TASKS

### 1. ADD `pymupdf4llm` dependency

- **IMPLEMENT**: Voeg `pymupdf4llm` toe aan `pyproject.toml` dependencies
- **VALIDATE**: `uv sync && python -c "import pymupdf4llm; print('OK')"`

### 2. CREATE `.agents/skills/documenten/SKILL.md`

- **IMPLEMENT**: Schrijf SKILL.md met:
  - YAML frontmatter: `name`, `description`, `domain`, `library`, `install`
  - Per primitief: mapping naar pymupdf4llm functie, parameters, return type, voorbeeldcode
  - Sectie over foutafhandeling (bestand niet gevonden, corrupt PDF)
  - Link naar officiele docs
- **PRIMITIEF-MAPPING**:

  | Primitief | pymupdf4llm / pymupdf call | Parameters | Return |
  |---|---|---|---|
  | `extract_text` | `pymupdf4llm.to_markdown(doc, pages=pages)` | `file_path`, `pages` (optioneel) | Markdown string |
  | `extract_tables` | `pymupdf.open(doc)[page].find_tables()` → `table.extract()` | `file_path`, `page` (optioneel) | Lijst van tabellen (lijst van rijen) |
  | `summarize_document` | `pymupdf4llm.to_markdown(doc)` → samenvatting door AI | `file_path`, `instruction` (optioneel) | Samenvatting als tekst |
  | `find_in_document` | `pymupdf4llm.to_markdown(doc)` → zoek in output | `file_path`, `query` | Gevonden passages |

- **PATTERN**: Volg het formaat van Anthropic's open Skills standaard (YAML frontmatter + Markdown body)
- **VALIDATE**: Bestand bestaat en is leesbaar: `cat .agents/skills/documenten/SKILL.md`

### 3. UPDATE `domain_registry.py` — Skill-registratie

- **IMPLEMENT**: Voeg toe na de bestaande `_implementations` dict (regel 73):
  ```python
  self._skills: dict[str, Path] = {}  # domein → SKILL.md pad
  ```
- **IMPLEMENT**: Nieuwe methode `register_skill(self, domain: str, skill_path: Path) -> None`:
  - Valideert dat domein in manifest staat
  - Valideert dat skill_path bestaat en leesbaar is
  - Slaat pad op in `_skills`
  - Registreert een `_make_skill_handler(domain, primitive, skill_path)` als Callable voor elke primitief van dat domein
- **PATTERN**: `register()` in `domain_registry.py:82-94`
- **IMPORTS**: `from pathlib import Path` (al aanwezig)
- **GOTCHA**: De bestaande `dispatch()` hoeft NIET aangepast — als we per primitief een callable registreren (die intern de skill-agent aanroept), werkt het bestaande dispatch-pad ongewijzigd. Dit is eleganter dan een apart dispatch-pad.
- **VALIDATE**: `ruff check domain_registry.py`

### 4. IMPLEMENT `_make_skill_handler()` in `domain_registry.py`

- **IMPLEMENT**: Factory-functie die per (domein, primitief) een closure retourneert:
  ```python
  def _make_skill_handler(skill_path: Path, domain: str, primitive: str) -> Callable:
      def handler(**params) -> Any:
          # 1. Lees SKILL.md
          skill_content = skill_path.read_text(encoding="utf-8")
          # 2. Maak pydantic-ai agent met skill als system prompt
          # 3. Geef de agent de primitief + params
          # 4. Agent voert pymupdf4llm code uit en retourneert resultaat
          ...
      return handler
  ```
- **DESIGN BESLISSING**: De skill-handler moet daadwerkelijk Python-code uitvoeren die de AI genereert op basis van de SKILL.md. Twee opties:
  - **Optie A (aanbevolen)**: De handler leest de SKILL.md, bepaalt welke pymupdf4llm call nodig is op basis van de primitief-naam en parameters, en voert die direct uit. De SKILL.md is dan een lookup-tabel, geen agent-prompt. Deterministisch, snel, betrouwbaar.
  - **Optie B**: Een pydantic-ai sub-agent krijgt de SKILL.md als context en genereert + voert code uit. Non-deterministisch, trager, maar maximaal flexibel.
  - **Hybride (aanbevolen voor PoC)**: Begin met Optie A voor de kernprimitieven (extract_text, extract_tables). Voeg Optie B toe voor `summarize_document` en `find_in_document` waar AI-interpretatie echte waarde toevoegt.
- **IMPORTS**: `import pymupdf4llm`, `import pymupdf`
- **GOTCHA**: `pymupdf4llm.to_markdown()` is synchroon — geen async nodig. Maar het kan traag zijn op grote PDFs. Overweeg een page-limit in de handler.
- **GOTCHA**: `pymupdf` importeert als `pymupdf` (niet `fitz` — dat is de oude naam, werkt nog wel maar `pymupdf` is canonical).
- **VALIDATE**: `ruff check domain_registry.py && python -c "from domain_registry import DomainRegistry"`

### 5. IMPLEMENT `register_documenten_skill()` in `domain_registry.py`

- **IMPLEMENT**: Convenience-methode analoog aan `register_taken()` (regel 168-173):
  ```python
  def register_documenten_skill(self) -> None:
      """Registreer het Documenten-domein via SKILL.md."""
      skill_path = Path(__file__).parent / ".agents" / "skills" / "documenten" / "SKILL.md"
      self.register_skill("Documenten", skill_path)
  ```
- **PATTERN**: `register_taken()` in `domain_registry.py:168-173`
- **VALIDATE**: `ruff check domain_registry.py`

### 6. ADD Documenten domein aan `domains.json`

- **IMPLEMENT**: Voeg toe na het Taken-blok:
  ```json
  "Documenten": {
    "name": "Documenten",
    "description": "PDF-documenten verwerken: tekst extraheren, tabellen uitlezen, samenvatten en doorzoeken. Werkt met lokale PDF-bestanden. Gebruik dit voor vragen als 'wat staat er in dit PDF', 'vat dit document samen', 'welke tabellen zitten in dit bestand'.",
    "context_vars": ["documents_dir"],
    "primitives": [
      {
        "name": "extract_text",
        "description": "Extraheer de volledige tekst uit een PDF-bestand als Markdown. Gebruik voor: 'wat staat er in dit document', 'lees dit PDF'. Geeft gestructureerde Markdown terug met headers, tabellen en lijsten behouden.",
        "parameters": ["file_path", "pages"]
      },
      {
        "name": "extract_tables",
        "description": "Vind en extraheer alle tabellen uit een PDF-bestand. Geeft per tabel een lijst van rijen terug. Gebruik voor: 'welke tabellen zitten in dit document', 'haal de tabel op uit pagina 3'.",
        "parameters": ["file_path", "page"]
      },
      {
        "name": "summarize_document",
        "description": "Vat de inhoud van een PDF-document samen. Optioneel met een specifieke instructie ('focus op de financiele gegevens'). Gebruik voor: 'vat dit document samen', 'waar gaat dit PDF over'.",
        "parameters": ["file_path", "instruction"]
      },
      {
        "name": "find_in_document",
        "description": "Doorzoek een PDF-document op een specifieke vraag of trefwoord. Geeft relevante passages terug. Gebruik voor: 'zoek in dit document naar X', 'staat er iets over Y in dit PDF'.",
        "parameters": ["file_path", "query"]
      }
    ]
  }
  ```
- **GOTCHA**: `documents_dir` toevoegen aan `USER_CONTEXT` in `ontleder_cli.py` en `USER_PREFS.md`
- **VALIDATE**: `python -c "import json; d=json.load(open('domains.json')); assert 'Documenten' in d; print('OK')"`

### 7. UPDATE `ontleder_cli.py` — context + registratie

- **IMPLEMENT**: Voeg `documents_dir` toe aan `USER_CONTEXT` (rond regel 40-49):
  ```python
  "documents_dir": _prefs.get("documents_dir", str(Path.home() / "Documents")),
  ```
- **IMPLEMENT**: In `main()` (rond regel 644-645), na `registry.register_taken()`:
  ```python
  registry.register_documenten_skill()
  ```
- **PATTERN**: `register_taken()` aanroep in `ontleder_cli.py:645`
- **VALIDATE**: `ruff check ontleder_cli.py`

### 8. UPDATE `tests/test_domain_registry.py` — domein-count + Skill tests

- **IMPLEMENT**: Update `test_from_json_laadt_alle_domeinen` (regel 58-67):
  - Verwacht 8 domeinen i.p.v. 7
  - Voeg `assert "Documenten" in domeinen` toe
- **IMPLEMENT**: Nieuwe test-fixture `registry_with_skill`:
  ```python
  @pytest.fixture
  def registry_with_skill(registry, tmp_path):
      """Registry met een mock SKILL.md voor Documenten."""
      skill_md = tmp_path / "SKILL.md"
      skill_md.write_text("---\nname: documenten\n---\nMock skill")
      registry.register_skill("Documenten", skill_md)
      return registry
  ```
- **IMPLEMENT**: Nieuwe tests:
  - `test_register_skill_registreert_alle_primitieven` — na `register_skill()` zijn alle 4 primitieven `is_implemented`
  - `test_register_skill_onbekend_domein` — `DomainNotFoundError`
  - `test_register_skill_ongeldig_pad` — `FileNotFoundError` of vergelijkbaar
  - `test_dispatch_skill_extract_text` — mock die controleert dat de handler wordt aangeroepen met juiste params
  - `test_skill_en_callable_naast_elkaar` — registreer Taken als callable en Documenten als skill, dispatch beide
  - `test_implementation_coverage_met_skill` — coverage telt Skill-implementaties mee
- **PATTERN**: Bestaande tests in `tests/test_domain_registry.py`
- **GOTCHA**: Mock de pymupdf4llm calls in tests — geen echte PDF-verwerking in unit tests
- **VALIDATE**: `pytest tests/test_domain_registry.py -v`

### 9. ADD testvragen D1-D5 aan `testset.json`

- **IMPLEMENT**: Voeg 5 Documenten-vragen toe (na T5):
  ```json
  {
    "id": "D1",
    "category": "Documenten",
    "question": "Wat staat er in het bestand rapport.pdf?",
    "notes": "Enkelvoudig, extract_text",
    "expected": {
      "domains": ["Documenten"],
      "steps": [{"domain": "Documenten", "primitive": "extract_text"}],
      "gaps": []
    }
  },
  {
    "id": "D2",
    "category": "Documenten",
    "question": "Vat het document jaarverslag-2025.pdf samen",
    "notes": "Enkelvoudig, summarize_document",
    "expected": {
      "domains": ["Documenten"],
      "steps": [{"domain": "Documenten", "primitive": "summarize_document"}],
      "gaps": []
    }
  },
  {
    "id": "D3",
    "category": "Documenten",
    "question": "Welke tabellen zitten er in factuur.pdf?",
    "notes": "Enkelvoudig, extract_tables",
    "expected": {
      "domains": ["Documenten"],
      "steps": [{"domain": "Documenten", "primitive": "extract_tables"}],
      "gaps": []
    }
  },
  {
    "id": "D4",
    "category": "Documenten",
    "question": "Zoek in het contract of er iets staat over opzegtermijn",
    "notes": "Enkelvoudig, find_in_document met query",
    "expected": {
      "domains": ["Documenten"],
      "steps": [{"domain": "Documenten", "primitive": "find_in_document"}],
      "gaps": []
    }
  },
  {
    "id": "D5",
    "category": "Documenten",
    "question": "Lees de bijlage uit de mail van de verzekeraar en maak er een taak van",
    "notes": "Multi-domein: Mail (search + read) → Documenten (extract_text of summarize) → Taken (create_task). Data-flow aanwezig.",
    "expected": {
      "domains": ["Mail", "Documenten", "Taken"],
      "steps": [
        {"domain": "Mail", "primitive": "search_emails"},
        {"domain": "Mail", "primitive": "read_email"},
        {"domain": "Documenten", "primitive": "extract_text"},
        {"domain": "Taken", "primitive": "create_task"}
      ],
      "gaps": []
    }
  }
  ```
- **GOTCHA**: D5 is ambitieus multi-domein. Mogelijk geeft het model een iets andere stap-volgorde. Acceptabel als de domeinen en primitieven kloppen.
- **VALIDATE**: `python -c "import json; d=json.load(open('testset.json')); print(f'{len(d)} vragen'); assert any(q['id']=='D1' for q in d)"`

### 10. HANDMATIG TESTEN via `--execute`

- **IMPLEMENT**: Leg een test-PDF neer (bijv. een simpel 1-pagina bestand)
- **VALIDATE**:
  ```bash
  python ontleder_cli.py -e -m flash-lite
  # Vraag: "Wat staat er in test.pdf?"
  # Verwacht: ontleding → Documenten/extract_text → Skill-dispatch → markdown output
  ```

---

## TESTING STRATEGY

### Unit Tests (pytest)

Focus op het Skill-mechanisme zelf, niet op pymupdf4llm (dat is een externe library):
- `register_skill()` registreert alle primitieven als `is_implemented`
- `register_skill()` weigert onbekende domeinen
- `register_skill()` weigert ongeldig/ontbrekend pad
- `dispatch()` via Skill-handler werkt met correcte parameters
- Skills en callables werken naast elkaar in dezelfde registry
- `implementation_coverage()` telt Skill-primitieven mee
- `to_toolset()` bevat Skill-primitieven met juiste namen (`Documenten__extract_text`)

### Integratie Tests (handmatig)

- `--execute` met een echte PDF: ontleding → dispatch → output
- Batch-run met D1-D5 vragen: ontleding correct?
- Foutscenario: bestand niet gevonden → nette foutmelding in `StepResult.error`

### Edge Cases

- PDF met alleen afbeeldingen (geen tekst) → `to_markdown()` levert weinig op, skill moet dit communiceren
- Zeer groot PDF (100+ pagina's) → page-limit in handler
- Corrupt PDF → pymupdf gooit `RuntimeError` → moet nette foutmelding opleveren
- Bestandspad met spaties of unicode

---

## VALIDATION COMMANDS

### Level 1: Syntax & Style
```bash
ruff check domain_registry.py ontleder_cli.py tests/test_domain_registry.py
```

### Level 2: Unit Tests
```bash
pytest tests/test_domain_registry.py -v
```

### Level 3: Ontleder Batch (regressie)
```bash
python ontleder_cli.py --batch --session skill-test
# Verwacht: alle bestaande vragen ongewijzigd + D1-D5 correct
```

### Level 4: Handmatige Execute Test
```bash
python ontleder_cli.py -e -m flash-lite
# Test: "Wat staat er in test.pdf?"
# Test: "Welke tabellen zitten in factuur.pdf?"
```

---

## ACCEPTANCE CRITERIA

- [ ] `pymupdf4llm` is geïnstalleerd en importeerbaar
- [ ] `.agents/skills/documenten/SKILL.md` bestaat met complete API-mapping
- [ ] `DomainRegistry.register_skill()` werkt en registreert alle primitieven van een domein
- [ ] `dispatch()` werkt transparant voor zowel callables als Skills
- [ ] Documenten-domein in `domains.json` met 4 primitieven
- [ ] Ontleder herkent Documenten-vragen correct (D1-D5)
- [ ] `--execute` voert Documenten-primitieven uit via Skill-dispatch
- [ ] Alle bestaande tests blijven groen (geen regressie)
- [ ] Nieuwe Skill-specifieke tests groen
- [ ] Ruff clean

## COMPLETION CHECKLIST

- [ ] Alle taken in volgorde afgerond
- [ ] Elke taak-validatie direct geslaagd
- [ ] Alle validatiecommando's succesvol uitgevoerd
- [ ] Volledige testsuite slaagt (unit + handmatig)
- [ ] Geen linting-fouten
- [ ] Handmatig testen bevestigt dat feature werkt
- [ ] Acceptatiecriteria allemaal voldaan
- [ ] Code gereviewd op kwaliteit en onderhoudbaarheid

## NOTES

### Architectuurbeslissing: Hybride Skill-dispatch

De kern van het experiment is de vraag: hoe dispatch je naar een Skill?

**Voor de PoC (dit plan):** Hybride aanpak:
- `extract_text` en `extract_tables` → **deterministisch** (SKILL.md als lookup, directe pymupdf4llm call)
- `summarize_document` en `find_in_document` → **AI-gestuurd** (pydantic-ai sub-agent met SKILL.md als context, want hier voegt AI-interpretatie waarde toe)

Dit geeft het beste van beide werelden en maakt het verschil tussen "Skill als documentatie" en "Skill als agent-instructie" concreet meetbaar.

### Waarom SKILL.md en niet gewoon meer Python-functies?

1. **Schaalbaarheid**: Een nieuw domein toevoegen = SKILL.md schrijven, niet code
2. **Aantoonbaarheid**: Dit is de PoC voor "PA bouwt eigen domeinen" (niveau 2-3 uit B-08)
3. **Leerbaarheid**: De Skill kan door de AI zelf verbeterd worden op basis van fouten
4. **Provider-agnostisch**: De SKILL.md is leesbaar door elk model (Gemini, Claude, GPT)

### Relatie met bestaande architectuur

- `domains.json` blijft single source of truth voor beschikbare domeinen + primitieven
- `DomainRegistry` blijft het dispatch-zenuwstelsel
- `register_skill()` is een alternatief voor `register()` — beide vullen `_implementations`
- `execute_plan()` in `ontleder_cli.py` hoeft **niet** aangepast — het roept `dispatch()` aan, en dat werkt ongewijzigd

### Bestandslocatie SKILL.md

`.agents/skills/documenten/SKILL.md` — volgt de conventie van Anthropic's open Skills standaard. De directory `.agents/skills/` is analoog aan `.agents/plans/` die al bestaat.
