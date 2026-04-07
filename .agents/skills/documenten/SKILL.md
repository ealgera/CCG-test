---
name: documenten
description: PDF-documenten verwerken via pymupdf4llm — tekst extraheren, tabellen uitlezen, samenvatten en doorzoeken
domain: Documenten
library: pymupdf4llm
library_version: ">=1.27"
install: "uv add pymupdf4llm"
docs: https://pymupdf.readthedocs.io/en/latest/pymupdf4llm/api.html
---

# Documenten Skill — PDF-verwerking via pymupdf4llm

Deze skill beschrijft hoe het Documenten-domein werkt. Elke primitief wordt vertaald naar
een specifieke pymupdf4llm of pymupdf API-call.

## Bibliotheek

- **pymupdf4llm** — converteert PDF naar Markdown, geoptimaliseerd voor LLM-input
- **pymupdf** — low-level PDF-verwerking (tabellen, pagina's, metadata)
- Installatie: `uv add pymupdf4llm` (pymupdf wordt automatisch mee-geïnstalleerd)

## Primitieven

### extract_text

Extraheer de volledige tekst uit een PDF als gestructureerde Markdown.

**Parameters:**
- `file_path` (str, verplicht) — pad naar het PDF-bestand
- `pages` (str, optioneel) — komma-gescheiden paginanummers (1-indexed voor gebruiker, 0-indexed voor API)

**API-call:**
```python
import pymupdf4llm

# Alle pagina's
md_text = pymupdf4llm.to_markdown(file_path)

# Specifieke pagina's (0-indexed)
md_text = pymupdf4llm.to_markdown(file_path, pages=[0, 1, 2])
```

**Return:** Markdown string met headers, tabellen en lijsten behouden.

**Foutafhandeling:**
- Bestand niet gevonden → `FileNotFoundError`
- Corrupt PDF → `RuntimeError` van pymupdf

---

### extract_tables

Vind en extraheer alle tabellen uit een PDF-bestand.

**Parameters:**
- `file_path` (str, verplicht) — pad naar het PDF-bestand
- `page` (int, optioneel) — specifieke pagina (0-indexed). Zonder: alle pagina's.

**API-call:**
```python
import pymupdf

doc = pymupdf.open(file_path)

# Alle pagina's
all_tables = []
for page_num, page in enumerate(doc):
    finder = page.find_tables()
    for table in finder.tables:
        all_tables.append({
            "page": page_num,
            "rows": table.extract()  # lijst van rijen, elke rij is een lijst van cellen
        })

# Specifieke pagina
page = doc[page_num]
finder = page.find_tables()
tables = [{"page": page_num, "rows": t.extract()} for t in finder.tables]
```

**Return:** Lijst van dicts met `page` (int) en `rows` (lijst van rijen).

---

### summarize_document

Vat de inhoud van een PDF samen. Dit is een AI-gestuurde primitief: de tekst wordt
eerst geëxtraheerd via pymupdf4llm, daarna samengevat door een LLM.

**Parameters:**
- `file_path` (str, verplicht) — pad naar het PDF-bestand
- `instruction` (str, optioneel) — specifieke samenvatinstructie, bijv. "focus op financiele gegevens"

**Stappen:**
1. Extraheer tekst: `pymupdf4llm.to_markdown(file_path)`
2. Stuur naar LLM met prompt: "Vat het volgende document samen. {instruction}"
3. Retourneer de samenvatting

**Return:** Samenvatting als tekst (string).

---

### find_in_document

Doorzoek een PDF op een specifieke vraag of trefwoord. AI-gestuurd: de tekst wordt
geëxtraheerd en vervolgens doorzocht/geïnterpreteerd door een LLM.

**Parameters:**
- `file_path` (str, verplicht) — pad naar het PDF-bestand
- `query` (str, verplicht) — zoekvraag of trefwoord

**Stappen:**
1. Extraheer tekst: `pymupdf4llm.to_markdown(file_path)`
2. Stuur naar LLM met prompt: "Zoek in het volgende document naar informatie over: {query}. Geef relevante passages terug."
3. Retourneer gevonden passages

**Return:** Relevante passages als tekst (string).

## Limieten en foutafhandeling

- **Maximaal 50 pagina's** per extractie om geheugen te beperken. Bij grotere documenten: gebruik `pages` parameter.
- **Bestand niet gevonden** → `FileNotFoundError` met duidelijke melding
- **Corrupt PDF** → `RuntimeError` van pymupdf → vang op en geef foutmelding
- **Geen tekst gevonden** (bijv. gescand document zonder OCR) → retourneer lege string met waarschuwing
