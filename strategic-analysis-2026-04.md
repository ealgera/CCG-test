# Strategische analyse: MyClaw — zijn we op de goede weg?

**Datum:** 2026-04-02  
**Aanleiding:** Groeiende twijfel over de richting van het project na herhaaldelijke handmatige interventies bij de CCG-pipeline. Vraag: is de architectuur houdbaar, of bouwen we een gedrocht?  
**Conclusie (vooruitlopend):** De architectuur is solide. De pijn zit in een te ambitieus zelfbouw-component en een gemiste kans met MCP.

---

## 1. Oorsprong en doel

MyClaw ontstond vanuit een concrete frustratie met bestaande PA-systemen (OpenClaw, MetaClaw als inspiratie): te los van structuur, te weinig veiligheid, te grote geheugenbestanden in markdown. De drie kernambities:

1. **Veiligheid** — geen ongecontroleerde code-uitvoering
2. **Structuur** — hub-and-spoke architectuur, niet één grote LLM-call
3. **Groei** — Sage die zichzelf uitbreidt, zodat niet bij elke nieuwe behoefte handmatig code geschreven hoeft te worden

De architecturale keuzes die volgden (PydanticAI, Docker-sandboxing, CCG-pipeline met Foundry Protocol) zijn allemaal verdedigbaar — en worden hieronder bevestigd door industrie-onderzoek.

---

## 2. Huidige staat — de eerlijke cijfers (peildatum 2026-04-02)

**Codebase:**
- 59 bronbestanden, ~11.000 regels productiecode
- ~5.600 regels tests (307 passing)
- 10 capabilities-modules, 2 headless-plugins, 7 spoke agents

**CCG-pipeline (uit database):**

| Meting | Waarde |
|--------|--------|
| Totaal build requests | 111 |
| Gebouwde candidates | 82 |
| Geslaagde evaluaties | 36/60 = **60%** |
| Gefaalde evaluaties | 24/60 = **40%** |
| Gepromoveerde candidates | **6 van 82 = 7,3%** |
| Meest voorkomende faal-label | `code_execution` — 15x |

De 6 gepromoveerde candidates zijn allemaal van de eerste twee weken (19–25 maart). Recentere, complexere cases (Calorie Tracker, Plex, Excel-agenda) lopen nog steeds regelmatig vast en vereisen handmatige hints of verifier-aanpassingen.

**Wat betrouwbaar werkt:**
- Vaste spokes: calendar, mail, weather, web, browser, news
- Telegram-integratie, scheduling (APScheduler), Pinecone-geheugen
- Observability (WebSocket UI, toolset-logging)
- Eenvoudige candidates: PDF-lezen, Excel-aanmaken, RSS-feeds

**Wat niet werkt zoals gehoopt:**
- Kandidaatgeneratie voor lokale REST APIs (calorie tracker, Plex): Builder volgt hints onbetrouwbaar
- `code_execution` subagents falen structureel (15 van 24 gefaalde evaluaties)
- Elke nieuwe integratie vereist een hint-bestand + allowlist-entry + eventuele verifier-aanpassing
- 40% faalpercentage zorgt voor zichtbare retry-cycli die als "niet slim" aanvoelen

---

## 3. De pijndiagnose

### 3a. De hints/verifier-spiraal

De Builder-LLM leest hints maar volgt ze niet altijd letterlijk op. Elke fix voegt een laag toe:
- Hint-bestanden → verifier compliance-checks → skeleton-injectie (backlog)
- Elke laag is een workaround voor een fundamenteel LLM-probleem: **code-generatie is niet deterministisch genoeg voor kritieke integraties met specifieke endpoints en env vars**

### 3b. De maintenance-last groeit sneller dan de betrouwbaarheid

Elke nieuwe lokale dienst vraagt: een hint-bestand schrijven, een URL toevoegen aan de allowlist, eventueel een verifier-regel. Dat is precies het handmatige werk dat CCG zou moeten elimineren. Dit is de kern van het "gedrocht"-gevoel.

### 3c. YouTube-enthousiasme vs. productiewerkelijkheid

De meeste enthousiaste demonstraties van zelfbouwende agents zijn onder gecontroleerde omstandigheden opgenomen. De dagelijkse praktijk van lange-termijn PA-gebruik ziet er anders uit. Zie sectie 5 voor de industrie-data hierover.

---

## 4. Wat de industrie doet (2025–2026)

### OpenClaw — het referentiepunt

OpenClaw is geen hub-and-spoke systeem zoals MyClaw. Het is een **platform**: een kleine gateway-kern (~8MB) met een plugin-ecosysteem en MCP als standaardprotocol. 210.000+ GitHub stars, community-gehard.

Het verschil: OpenClaw is generiek en extensibel via plugins. MyClaw is doelgericht en op maat. Dat is geen zwakte — een purpose-built systeem kan dingen die een generiek platform niet doet. **OpenClaw's keuze voor MCP als standaard voor alle capabilities is het model dat de industrie volgt: elke integratie = een MCP-server.**

### MetaClaw — interessant onderzoek, niet voor productie

MetaClaw (UNC Chapel Hill, maart 2026) is online reinforcement learning bovenop een bestaand agent-systeem: LoRA fine-tuning die live draait op basis van successen en mislukkingen. Benchmark-cijfers zijn indrukwekkend (task completion 21% → 40%), maar:

- **Alignment drift** door fine-tuning is een bewezen risico (misalignment scores van 70%+ op multimodale evaluaties bij smal fine-tunen)
- **Catastrofisch vergeten** is niet opgelost
- Nog geen onafhankelijke security-audit

**Conclusie: research-grade, niet productie-klaar. Niet aanraken.**

### Bredere landschapsbevindingen

| Framework | Sterk punt | Productiebetrouwbaarheid | Zelfuitbreiding |
|-----------|-----------|--------------------------|-----------------|
| LangGraph | Deterministische stateful workflows | Hoog | Nee |
| CrewAI | Multi-agent rol-gebaseerde teams | Medium-hoog | Nee |
| OpenHands/CodeAct | Software-engineering taken | Medium (53% SWE-bench) | Beperkt |
| AutoGPT | Autonoom doel-gericht | Laag | Nee |
| n8n / Langflow | Visuele workflows + LLM-stappen | Hoog (deterministisch) | Nee |
| OpenClaw | Generieke PA + tool-ecosysteem | Medium-hoog | Via plugins/MCP |
| MetaClaw | Continual learning op agent | Research-grade | Ja (risicovol) |

**Sleutelverschuiving in 2026:** De consensus onder productie-engineers is dat **de meeste productie-agents helemaal niet zo agentisch zijn**. Ze zijn grotendeels deterministische software met kleine, zorgvuldig gecontroleerde LLM-stappen. LangGraph is de dominante keuze voor engineers die ontdekt hebben dat vrij-vorm conversationele agents te onvoorspelbaar zijn. AutoGPT wordt als grotendeels obsoleet beschouwd voor productiegebruik.

---

## 5. Het zelfbouw-patroon — legitiem of anti-patroon?

### De onderzoekscase (optimistisch)

De ToolMaker paper (arXiv:2502.11705, mei 2025) toont aan dat een LLM-agent autonoom GitHub-repos kan omzetten naar LLM-compatibele tools met 80% correctheid op een gecureerde benchmark. SICA toonde 17-53% prestatieverbeteringen via agents die hun eigen broncode aanpassen.

### De productiewerkelijkheid (nuchter)

1. **80% op een gecureerde benchmark ≠ 80% in productie.** Productie-tool-generatie moet omgaan met: ongedocumenteerde edge cases, dependency-conflicten, versie-skew, authenticatieflows, foutmodi die de LLM nooit gezien heeft.

2. **De zelfcorrectie-lus is een verborgen kost.** Een gefaalde tool-generatie is een gebruikszichtbaar faalmoment. "Ik kon dat niet doen, laat me een andere aanpak proberen" erodeert vertrouwen.

3. **Tool-hallucinatie** is een apart probleem: de LLM hallucineert API-endpoints, parameternamen, library-functies die er geldig uitzien maar niet bestaan.

4. **12-Factor Agents framework (juni 2025)** — analyse van 100+ productie-agent implementaties: *"Find the simplest solution possible, and only increase complexity when needed."* Self-modifying agents zonder human-in-the-loop zijn expliciet als anti-patroon aangemerkt.

5. **OWASP AI Agent Security Top 10 (2026)** noemt "tool misuse" en "excessive agency" als toprisico's. De aanbevolen mitigatie is strict tool allowlisting en human-in-the-loop gates voor nieuwe acties — het tegenovergestelde van autonome tool-generatie.

### Maar: het Foundry Protocol is het juiste model

De industrie-analyse concludeert letterlijk:

> *"generate → sandbox test → score → human review → promote"*

...is het correcte patroon voor agent-gegenereerde tools. **Dat is precies wat het MyClaw Foundry Protocol doet.** De CCG-pipeline is architectureel correct. Het is een anti-patroon als de agent direct uitvoert zonder gate — niet als er een evaluatiecyclus omheen zit.

---

## 6. Conclusie: de architectuur is goed, de richting scherper

### Wat goed is en behouden moet worden

- **Hub-and-spoke + Docker-sandboxing:** correct beveiligingsmodel, goed doordacht, industry-aligned
- **Foundry Protocol met evaluatiegating:** architectureel het juiste model voor agent-gegenereerde tools
- **Vaste spokes (calendar, mail, weather, etc.):** betrouwbaar, waardevol
- **Observability, RAG-geheugen, scheduling:** solide fundament

### Wat bijgestuurd moet worden

**1. Nieuwe integraties via MCP, niet via CCG-pipeline**

Lokale diensten (Plex, CalorieTracker, toekomstige services): schrijf een MCP-server van ~100 regels in plaats van een hint-bestand + builder + verifier-trajectorie van meerdere sessies. Claude praat native met MCP-servers. De integratie is direct bruikbaar, geen bouwstraat nodig.

**2. Bevries de CCG-complexiteit na de verifier compliance-check (B-02)**

De hints/verifier/skeleton-spiraal heeft een grens. B-02 (deterministische compliance-check) is de juiste volgende stap. Daarna: alleen verdere CCG-complexiteit als de data aantoont dat het nodig is, niet speculatief.

**3. Herdefinieer "zelfstandig"**

De huidige definitie: *Sage genereert en verifieert zijn eigen Python-code voor nieuwe integraties.*  
Een realistischere definitie: *Sage detecteert een gap, de integratie wordt toegevoegd als MCP-server, Sage gebruikt hem direct.*

Minder magisch, aanzienlijk betrouwbaarder.

**4. Accepteer Sage als gecureerde PA met selectieve zelfuitbreiding**

Sage is op zijn best als curator met gereedschap: hij kiest het juiste tool, combineert ze slim, communiceert helder. Dat doet hij al goed voor de vaste spokes. Het Foundry Protocol blijft waardevol voor taken waar het aantoonbaar werkt (eenvoudige, goed gedefinieerde capabilities). Het is geen falen om voor complexe integraties handmatig een MCP-server te schrijven.

---

## 7. Het labelsysteem — hoe capability gap detection werkt

Een essentieel onderdeel van het zelflerende vermogen is het labelsysteem waarmee Sage bepaalt of hij een taak aankan of iets nieuws moet bouwen. Het systeem bestaat uit vier lagen.

### Laag 1 — Taxonomy: de vaste woordenschat (`capabilities/taxonomy.py`)

Één centrale `CapabilityLabel` enum met ~23 genormaliseerde labels, verdeeld in twee groepen:

**Actieve capabilities** (Sage heeft ze al):
`weather_forecast`, `email_read`, `calendar_write`, `web_search`, `news_rss`, `memory_search`, `workspace_write`, etc.

**Gap-labels** (Sage herkent ze, maar heeft ze nog niet):
`data_extraction`, `api_integration`, `code_execution`, `file_processing`, `image_processing`, etc.

Elk gap-label heeft twee eigenschappen vastgelegd:
- **`PRIMITIVE_MAP`** — bouwbaarheidscheck: welke bestaande capabilities aanwezig moeten zijn voordat dit gebouwd kan worden. `code_execution` vereist `DOCKER_SUBAGENT`. Als dat primitief aanwezig is in de registry → bouwbaar.
- **`RUNTIME_TYPE_MAP`** — hoe het candidate moet draaien: `skill` (deterministisch, in-process, alleen stdlib) of `subagent` (non-deterministisch, LLM of externe API, Docker-geïsoleerd). Als één buildable label `subagent` vereist, wordt de hele build een subagent.

### Laag 2 — Registry: de actuele snapshot (`capabilities/registry.py`)

Bij elke request opnieuw opgebouwd uit drie bronnen:
1. **6 hardcoded spoke agents** — elk met hun labels (`weather_agent` → `{weather_forecast, location_lookup}`)
2. **Coordinator built-in tools** — memory, scheduling, workspace I/O, Foundry; geregistreerd zodat ze geen false-positive gaps triggeren
3. **Dynamische Foundry skills** — gescand via `ast.parse()` uit `.agents/skills/*.py`; labels uit companion `.json` metadata

De registry levert `get_all_labels()` — de verzameling van alles wat Sage op dit moment kan.

### Laag 3 — Task Graph: de vraag ontleden (`capabilities/task_graph.py`)

Tweestaps beslissing of planning nodig is:

**Stap 1 — regex heuristic (`needs_task_graph`):** Snelle patronencheck (<1ms). Begroetingen en enkelvoudige domeinen (`"wat is het weer?"`) gaan direct. Multi-step signalen (`vergelijk`, `analyseer`, `combineer`) of cross-domain triggers (keywords van 2+ domeinen) activeren planning.

**Stap 2 — LLM fallback (`classify_complexity`):** Als de regex twijfelt, één goedkope LLM-call (`CHEAP_CODER`) die bepaalt: simple of complex?

Bij complex: een tweede LLM-call genereert een **Task Graph** — gestructureerde JSON met stappen, afhankelijkheden en per stap de `required_capabilities`. Elke capability is ofwel een bekende label (`code_execution`) ofwel een `DYNAMIC:beschrijvende_naam` voor iets buiten de taxonomy.

### Laag 4 — Gap Detector: vergelijken en beslissen (`capabilities/gap_detector.py`)

Volledig deterministisch, geen LLM:

```
required_labels (uit Task Graph)
    - available_labels (uit Registry)
    = missing_labels
```

Per missing label:
- `DYNAMIC:*` → altijd bouwbaar (Builder krijgt hints als spec)
- Bekend taxonomy-label → check of primitives aanwezig zijn in registry
- Onbekend label → unbuildable

Uitkomst: `GapResult` met `has_gap`, `buildable`, `recommended_type` (skill/subagent), `unbuildable_labels`.

### Het volledige pad bij een nieuwe vraag

```
Vraag binnenkomt
    → needs_task_graph? (regex, <1ms)
        nee → directe route naar bestaande spokes
        ja  → classify_complexity? (LLM, ~200ms)
                nee → directe route
                ja  → generate_task_graph (LLM, ~500ms)
                        → detect_gap (deterministisch, <1ms)
                            geen gap  → execute met bestaande capabilities
                            bouwbaar  → BuildRequest → Builder → Verifier → activate
                            onbouwbaar → fail gracefully
```

### De zwakke plek

Het kwetsbare punt is de mapping van gebruikersvraag naar labels: dat is LLM-werk. De Task Graph generator kan een `DYNAMIC:`-label verzinnen voor iets wat al in de taxonomy zit, of twee capabilities samenvoegen tot één stap. De `DYNAMIC:`-prefix is tegelijk de sterkste en zwakste kant: vangt alles buiten de taxonomy, maar laat de Builder zonder scherpe specificatie werken.

---

## 8. Hoe andere systemen capability gap detection aanpakken

### Label-taxonomy (meest gangbaar)

LangChain's tool registry, OpenAI function calling en MyClaw's `CapabilityRegistry` gebruiken allemaal hetzelfde principe: taken → capability-labels, gap detection = set-verschil. Niets bijzonders, maar bewezen werkbaar.

Het **label-vocabulaire-probleem is universeel en onopgelost.** Elk systeem stuit erop: de LLM verzint labels die niet in de taxonomy passen. Alle systemen gebruiken dezelfde workarounds (alias-tabellen, vaste labellijst in system prompt, fuzzy matching). Geen ervan is robuust bij een genuïef nieuw domein.

### LangGraph en CrewAI — geen gap detection

Verrassend simpel: **ze doen het niet.** LangGraph verwacht een handmatige fallback-edge naar een "human-in-the-loop" node. CrewAI kent tools toe bij constructietijd; bij een ontbrekend tool faalt de taak stil of hallucineert de agent. Geen enkel mechanisme vergelijkbaar met de CCG-pipeline. Beide gaan uit van een vaste toolset bij ontwerp.

### Embedding-gebaseerde aanpak (Gorilla, ToolBench)

Tool-descriptions worden geïndexed, inkomende taken worden gematcht via cosine similarity. Gorilla (Berkeley, 2023) toonde ~30% minder gehallucineerde API-calls vs. GPT-4 zonder retrieval.

**Werkt goed bij:** grote, stabiele tool-registries (50+ tools).  
**Werkt niet goed bij:** tools met vergelijkbare beschrijvingen maar verschillende contracten. Retourneert altijd de dichtstbijzijnde buur, ook als geen enkel tool geschikt is — drempel kalibreren is lastig.

Voor MyClaw op de huidige schaal (~20 tools) terecht niet geïmplementeerd.

### Twee-laags registry (voor 50+ tools — MyClaw backlog B-06)

Geaccepteerde oplossing bij groeiende toolsets:
1. **Laag 1:** Embedding-retrieval selecteert 5–10 kandidaat-tools
2. **Laag 2:** LLM maakt finale keuze uit shortlist

Microsoft's MemoryBank en ToolBench's APIRetriever gebruiken dit. MyClaw's `matches_known_domain()` is al embryonisch dit patroon (domein-classifier eerst, tool-selectie binnen domein).

### Voyager (NVIDIA, 2023) — dichtstbij MyClaw's CCG

Het meest relevante precedent. Voyager is een Minecraft-agent die:
1. Capability gaps detecteert
2. Nieuwe skills schrijft (JavaScript-functies)
3. Ze verifieert via een critic
4. Ze opslaat in een skill-library

**Verschil met MyClaw:** Voyager gebruikt een *curriculum* (taak-moeilijkheidsprogressie die bepaalt wanneer een nieuwe skill gebouwd wordt). MyClaw triggert on-demand. Beide zijn valide strategieën; on-demand is praktischer voor een PA.

### Builder hints = retrieval-augmented generation (bewezen aanpak)

APIBench/Gorilla-onderzoek bevestigt: een kleiner model gefinetuned op API-documentatie verslaat GPT-4 op bekende API's. Op onbekende API's is de dominante strategie: **de tool-documentatie on-the-fly meegeven aan het model tijdens inferentie.** Dat is precies wat MyClaw's builder hints doen. De aanpak is correct en literatuur-onderbouwd.

### Overzicht: gap detection aanpakken vergeleken

| Aanpak | Wie | Schaal | Status in MyClaw |
|--------|-----|--------|-----------------|
| Vaste taxonomy + set-verschil | MyClaw, LangChain, OpenAI | <30 tools | ✅ Geïmplementeerd |
| LLM-as-router (toon alle tools) | Meeste frameworks | <20 tools | ✅ Geïmplementeerd (coordinator) |
| Embedding retrieval | Gorilla, ToolBench | 50+ tools | ⏸️ Backlog B-06 (nog niet nodig) |
| Twee-laags registry | MemoryBank, APIRetriever | 50+ tools | ⏸️ Backlog B-06 |
| CCG-pipeline (build on demand) | MyClaw, Voyager | Uniek | ✅ Geïmplementeerd, fragmentarisch bewezen |
| LangGraph/CrewAI gap detection | — | — | ❌ Bestaat niet in die frameworks |

**Conclusie:** MyClaw's aanpak is architectureel correct en staat dicht bij de onderzoeksfrontlinie. Het label-vocabulaire-probleem is onopgelost in de gehele industrie — het is geen MyClaw-specifiek mankement. De builder hints als RAG-mechanisme zijn precies wat de wetenschap aanbeveelt.

---

## 9. Pad vooruit (concreet)

| Prioriteit | Actie |
|------------|-------|
| Nu | B-01: commit/push uncommitted changes |
| Nu | B-02: verifier hint compliance check implementeren |
| Daarna | Nieuwe lokale integraties als MCP-servers (niet via CCG) |
| Daarna | B-04: hint-driven env vars (structureel opruimen van allowlist) |
| Bewaken | Maintenance-last per nieuwe integratie bijhouden; als hints+verifierregels blijven groeien → fundamentele herziening |
| Uitgesteld | B-06 (two-layer registry) en B-07 (productie-deployment) pas aanpakken wanneer relevant |
| Niet doen | MetaClaw-stijl online LoRA fine-tuning: research-grade, alignment-risico, niet geschikt voor productie |

---

## Bronnen (webonderzoek 2026-04-02, twee sessies)

- [GitHub - openclaw/openclaw](https://github.com/openclaw/openclaw)
- [OpenClaw Architecture Deep Dive - DeepWiki](https://deepwiki.com/openclaw/openclaw/15.1-architecture-deep-dive)
- [GitHub - aiming-lab/MetaClaw](https://github.com/aiming-lab/MetaClaw)
- [MetaClaw: Continual Meta-Learning for LLM Agents - EmergentMind](https://www.emergentmind.com/papers/2603.17187)
- [LLM Agents Making Agent Tools (arXiv:2502.11705)](https://arxiv.org/abs/2502.11705)
- [12-Factor Agents: Building Reliable LLM Applications](https://www.learn-agentic-ai.com/en/blog/12-factor-agents-building-reliable-llm-applications)
- [Building Effective AI Agents - Anthropic](https://www.anthropic.com/research/building-effective-agents)
- [OWASP AI Agent Security Top 10 2026](https://medium.com/@oracle_43885/owasps-ai-agent-security-top-10-agent-security-risks-2026-fc5c435e86eb)
- [Safe LoRA - arXiv](https://arxiv.org/abs/2405.16833)
- [Narrow Fine-Tuning Erodes Safety Alignment - arXiv](https://arxiv.org/pdf/2602.16931)
- [OpenHands CodeAct 2.1 - 53% SWE-bench](https://openhands.dev/blog/openhands-codeact-21-an-open-state-of-the-art-software-development-agent)
- [Agentic Engineering Patterns - Simon Willison](https://simonwillison.net/guides/agentic-engineering-patterns/)
- [LangGraph vs CrewAI vs AutoGen - o-mega.ai](https://o-mega.ai/articles/langgraph-vs-crewai-vs-autogen-top-10-agent-frameworks-2026)
- [Multi-Agent Orchestration Enterprise Strategy - OnAbout](https://www.onabout.ai/p/mastering-multi-agent-orchestration-architectures-patterns-roi-benchmarks-for-2025-2026)
- [Gorilla: Large Language Model Connected with Massive APIs (arXiv:2305.15334)](https://arxiv.org/abs/2305.15334)
- [Voyager: An Open-Ended Embodied Agent with LLMs (arXiv:2305.16291)](https://arxiv.org/abs/2305.16291)
- [ToolBench: Facilitating Large Language Models to Master 16000+ Real-world APIs](https://arxiv.org/abs/2307.16789)
- [ToolACE: Winning the Points of LLM Function Calling (arXiv:2409.00920)](https://arxiv.org/abs/2409.00920)
- [Self-RAG: Learning to Retrieve, Generate, and Critique (arXiv:2310.11511)](https://arxiv.org/abs/2310.11511)
