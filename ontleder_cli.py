import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from pydantic_ai import Agent

# Laad .env (Google API key)
load_dotenv()

# ─────────────────────────────────────────────────────────────
# 1. Gebruikerscontext — geladen uit USER_PREFS.md
# ─────────────────────────────────────────────────────────────
USER_PREFS_FILE = Path("USER_PREFS.md")

def load_user_prefs(path: Path = USER_PREFS_FILE) -> dict:
    """Laad gebruikersvoorkeuren uit YAML-frontmatter van USER_PREFS.md."""
    if not path.exists():
        return {}
    content = path.read_text(encoding="utf-8")
    if not content.startswith("---"):
        return {}
    parts = content.split("---", 2)
    if len(parts) < 3:
        return {}
    try:
        return yaml.safe_load(parts[1]) or {}
    except yaml.YAMLError:
        return {}

_prefs = load_user_prefs()

USER_CONTEXT = {
    "user_name":      _prefs.get("naam", "Gebruiker"),
    "user_location":  _prefs.get("locatie", "Amsterdam"),
    "mailbox_email":  _prefs.get("emailadres", "gebruiker@example.com"),
    "calendar_id":    _prefs.get("calendar_id", "primary"),
    "plex_server":    _prefs.get("plex_server", "http://localhost:32400"),
    "plex_libraries": [_prefs.get("plex_bibliotheek", "MyMusic")],
    "rss_feeds":      _prefs.get("rss_feeds", []),
}

# ─────────────────────────────────────────────────────────────
# 2. Domein-definities — geladen uit domains.json (MCP capability manifest)
# ─────────────────────────────────────────────────────────────
REGISTRY_FILE = Path("domains.json")

class Primitive(BaseModel):
    name: str
    description: str
    parameters: List[str] = Field(default_factory=list)

class Domain(BaseModel):
    name: str
    description: str
    context_vars: Dict[str, str] = Field(default_factory=dict)  # naam → waarde
    primitives: List[Primitive]

def load_registry(path: Path = REGISTRY_FILE, context: dict = None) -> Dict[str, Domain]:
    """Laad MCP capability manifest uit domains.json en los context_vars op uit USER_CONTEXT."""
    if context is None:
        context = {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    domains = {}
    for key, entry in raw.items():
        resolved_vars = {var: str(context.get(var, "")) for var in entry.get("context_vars", [])}
        domains[key] = Domain(
            name=entry["name"],
            description=entry["description"],
            context_vars=resolved_vars,
            primitives=[Primitive(**p) for p in entry["primitives"]],
        )
    return domains

DOMAINS = load_registry(REGISTRY_FILE, USER_CONTEXT)

# ─────────────────────────────────────────────────────────────
# 3. Structured output model
# ─────────────────────────────────────────────────────────────
class ParsedStep(BaseModel):
    domain: str
    primitive: str
    context_used: List[str] = Field(default_factory=list)   # welke context_vars zijn gebruikt als standaard
    parameters: Dict[str, Any] = Field(default_factory=dict)
    # naam van de output van deze stap; volgende stappen verwijzen ernaar via parameters
    output_as: Optional[str] = None

class OntledingResult(BaseModel):
    domains: List[str]
    steps: List[ParsedStep]
    gaps: List[str] = Field(
        default_factory=list,
        description=(
            "Ontbrekende primitieven of domeinen die de vraag vereist maar niet beschikbaar zijn. "
            "Één zin per gap, bijv. 'get_sun_times ontbreekt' of 'WhatsApp domein niet beschikbaar'. "
            "Leeg als alles beschikbaar is."
        ),
    )
    explanation: str = ""

class VerifyResult(BaseModel):
    corrected: OntledingResult
    was_corrected: bool
    corrections: List[str] = Field(default_factory=list)

class GapSpec(BaseModel):
    description: str        # uit gaps: List[str] (LLM output)
    build_type: str         # "extend_server" | "new_server" | "unknown"
    target_domain: str      # domein waar de gap bij hoort
    suggested_primitive: str  # naam van de te bouwen MCP tool
    api_hint: str           # welke API/library dit zou implementeren

BUILD_CATALOG_FILE = Path("BUILD_CATALOG.json")

DEFAULT_MODEL = "google-gla:gemini-flash-lite-latest"
MODELS = {
    "flash-lite": "google-gla:gemini-flash-lite-latest",   # snel, goedkoop
    "flash":      "google-gla:gemini-3-flash-preview",     # gebalanceerd
    "pro":        "google-gla:gemini-3.1-pro-preview",     # meest capabel
}
LOG_FILE = Path("ontleder_log.jsonl")
TESTSET_FILE = Path("testset.json")

SYSTEM_PROMPT = (
    "Je bent een extreem precieze ontleder voor Sage (persoonlijke assistent). "
    "Gebruik UITSLUITEND de domeinen en primitieven die in de prompt staan. Verzin geen nieuwe primitieven. "

    "\n\nRegel: gebruik zo min mogelijk stappen. "
    "Voeg geen voorzorgsstap toe als één primitief de vraag direct beantwoordt. "
    "Voorbeeld: 'hoeveel tracks heeft Abbey Road' → direct get_album_tracks, NIET eerst search_music_library. "
    "Voorbeeld: 'heb ik een verjaardag volgende maand' → direct search_events met trefwoord, NIET eerst list_events. "
    "De economieregel geldt uitsluitend voor overbodige opzoekstappen, NIET voor noodzakelijke actiestappen. "
    "Een actiestap die in de vraag gevraagd wordt (send_email, reply_email, mark_email_read, create_event, "
    "update_event, add_feed, enzovoort) geef je altijd terug als aparte stap. "
    "Voeg ook geen opzoekstappen toe voor informatie die de gebruiker al heeft verstrekt "
    "of die de primitief niet als vereiste parameter heeft. "

    "\n\nRegel: jij bent een PLANNER, geen executor. "
    "Geef alle benodigde stappen terug ook als de parameters van een latere stap "
    "afhangen van de output van een eerdere stap. "
    "Voorbeeld: 'plan een barbecue voor het eerste weekend met goed weer' → "
    "stap 1: get_weather_forecast, stap 2: create_event (ook al weet je de datum nog niet). "
    "De runtime-afhankelijkheid los je op met output_as en parameter-verwijzingen, niet door stappen weg te laten. "

    "\n\nRegel: gap-herkenning. "
    "Als geen enkele beschikbare primitief het gevraagde concept ondersteunt, geef dan lege stappen terug "
    "en leg in explanation uit waarom. "
    "Gebruik NOOIT een naburige primitief als workaround voor een ontbrekend concept. "
    "Voorbeelden van ontbrekende concepten: zonsopgang/zonsondergang, historisch weer, astronomische data. "
    "Gebruik get_current_weather of get_weather_forecast NIET voor deze gevallen. "
    "Vul het gaps-veld in met elk ontbrekend concept dat je herkent (één zin per gap). "

    "\n\nRegels voor context_used: "
    "Vul context_used ALTIJD in voor elke stap die een context_var als standaardwaarde gebruikt. "
    "Gebruik de exacte sleutelnaam uit de gebruikerscontext. Voorbeelden: "
    "locatie niet genoemd → context_used=['user_location']; "
    "eigen mailbox → context_used=['mailbox_email']; "
    "eigen agenda → context_used=['calendar_id']; "
    "Plex-bibliotheek → context_used=['plex_libraries']; "
    "feeds niet gespecificeerd → context_used=['rss_feeds']. "
    "Laat context_used leeg ([]) alleen als de gebruiker alle benodigde waarden expliciet heeft opgegeven. "

    "\n\nRegels voor output_as en data-flow: "
    "output_as is de naam die je geeft aan de OUTPUT van DEZE stap, zodat een volgende stap ernaar kan verwijzen. "
    "Geef elke stap waarvan de output door een latere stap gebruikt wordt een output_as naam, bijv. 'step_1_result'. "
    "In de parameters van de volgende stap verwijs je naar die naam als waarde, bijv. {'message_id': 'step_1_result'}. "
    "Stappen die niemand anders nodig heeft krijgen geen output_as. "

    "\n\nGeef altijd ALLE benodigde stappen terug — ook tussenliggende ophaalstappen (bijv. eerst zoeken, dan lezen)."
)

VERIFY_SYSTEM_PROMPT = (
    "Je bent een conservatieve reviewer voor de Sage ontleder. "
    "Je ontvangt een gebruikersvraag en een eerste ontleding. Corrigeer ALLEEN aantoonbare fouten. "
    "Bij twijfel: laat de ontleding ongewijzigd. Raak niets aan wat correct is. "
    "Gebruik uitsluitend domeinen en primitieven die in de beschikbare lijst staan. "

    "\n\nDRIE ABSOLUTE REGELS — deze gaan boven alles:"

    "\n\n► PLANNER-REGEL: de ontleder is een planner, geen executor. "
    "Stappen waarvan de parameters pas bekend zijn na een eerdere stap MOGEN en MOETEN aanwezig zijn. "
    "Verwijder NOOIT een stap omdat de parameters ervan nog onbekend zijn. "
    "Voorbeeld: create_event na get_weather_forecast is correct, ook zonder bekende datum."

    "\n\n► GAP-REGEL: als geen enkele primitief een concept ondersteunt, zijn lege stappen correct. "
    "Gebruik NOOIT een alternatieve primitief als workaround voor een ontbrekend concept. "
    "Voorbeeld: zonsondergang → geen primitief → lege stappen correct, NIET extract_content gebruiken. "
    "Voorbeeld: WhatsApp → geen primitief → lege stappen correct, NIET send_email of search_events toevoegen."

    "\n\n► ECONOMIE-REGEL: voeg geen stappen toe die de vraag niet expliciet vraagt. "
    "search_emails voor 'toon mails' is voldoende — voeg GEEN read_email toe tenzij de inhoud "
    "van het bericht nodig is voor een volgende actie die de vraag vraagt."

    "\n\nChecklist (alleen controleren, niet creatief aanvullen):"

    "\n\n1. VOLLEDIGHEID — ontbreekt een GEVRAAGDE actie?"
    "\n   - Bevat de vraag een schrijf- of muteeractie (send, reply, create, update, mark, "
    "archive, trash, add_feed)? Dan moet die actie als stap aanwezig zijn."
    "\n   - Heeft een reply/beantwoord-actie de berichtinhoud nodig die NIET in de vraag staat? "
    "Voeg dan read_email toe. Staat de reply-tekst al in de vraag? Dan is read_email NIET nodig."
    "\n   - Controleer of stappen van alle benodigde domeinen aanwezig zijn."

    "\n\n2. OVERBODIGE STAPPEN — is een stap aantoonbaar overbodig?"
    "\n   - Overbodig = output wordt niet gebruikt door latere stap ÉN vraag is beantwoord zonder hem."
    "\n   - Twijfelgeval? Laat de stap staan."

    "\n\n3. DATA-FLOW — ontbreekt een output_as die door een latere stap gebruikt wordt?"
    "\n   - Alleen corrigeren als een verwijzing naar een vorige stap aantoonbaar ontbreekt."

    "\n\n4. DOMEIN-CONSISTENTIE — bevat domains een domein dat geen enkele stap gebruikt?"
    "\n   - Uitzondering: bij gap-vragen mag het herkende domein in domains staan zonder stappen."

    "\n\nAls de ontleding correct is: geef was_corrected=false en corrections=[]."
    "\nAls je corrigeert: beschrijf elke correctie in één zin in corrections."
)

# ─────────────────────────────────────────────────────────────
# 4. Agent factory
# ─────────────────────────────────────────────────────────────
def make_agent(model_id: str) -> Agent:
    return Agent(model=model_id, output_type=OntledingResult, system_prompt=SYSTEM_PROMPT)

def make_verify_agent(model_id: str) -> Agent:
    return Agent(model=model_id, output_type=VerifyResult, system_prompt=VERIFY_SYSTEM_PROMPT)

# Module-level agent + actief model-ID (standaard); worden vervangen in main() bij --model flag
_agent: Optional[Agent] = None
_verify_agent: Optional[Agent] = None
_active_model_id: str = DEFAULT_MODEL

def get_agent() -> Agent:
    global _agent
    if _agent is None:
        _agent = make_agent(DEFAULT_MODEL)
    return _agent

def get_verify_agent() -> Agent:
    global _verify_agent
    if _verify_agent is None:
        _verify_agent = make_verify_agent(DEFAULT_MODEL)
    return _verify_agent

# ─────────────────────────────────────────────────────────────
# 5. De ontleder
# ─────────────────────────────────────────────────────────────
def ontleed_vraag(vraag: str) -> OntledingResult:
    domain_info = json.dumps(
        {k: v.model_dump() for k, v in DOMAINS.items()},
        indent=2,
        ensure_ascii=False
    )
    context_info = json.dumps(USER_CONTEXT, indent=2, ensure_ascii=False)
    today = datetime.now().strftime("%Y-%m-%d")

    prompt = f"""Vandaag is: {today}

Beschikbare domeinen en primitieven:
{domain_info}

Gebruikerscontext (gebruik als standaardwaarde wanneer de gebruiker geen specifieke waarde noemt):
{context_info}

Vraag: "{vraag}"

Geef een volledige, gestructureerde ontleding met ALLE benodigde stappen."""

    result = get_agent().run_sync(prompt)
    ontleding = result.output

    # Deterministische domein-consistentiecheck:
    # als er stappen zijn, moet domains exact overeenkomen met de domeinen in die stappen.
    if ontleding.steps:
        used = sorted(set(s.domain for s in ontleding.steps))
        if sorted(ontleding.domains) != used:
            ontleding.domains = used

    return ontleding

def verify_ontleding(vraag: str, first_result: OntledingResult) -> VerifyResult:
    domain_info = json.dumps(
        {k: v.model_dump() for k, v in DOMAINS.items()},
        indent=2,
        ensure_ascii=False
    )
    context_info = json.dumps(USER_CONTEXT, indent=2, ensure_ascii=False)

    prompt = f"""Beschikbare domeinen en primitieven:
{domain_info}

Gebruikerscontext:
{context_info}

Vraag: "{vraag}"

Eerste ontleding (te reviewen):
{json.dumps(first_result.model_dump(), indent=2, ensure_ascii=False)}

Controleer de ontleding op alle punten uit de checklist en geef een gecorrigeerde versie terug."""

    result = get_verify_agent().run_sync(prompt)
    return result.output

# ─────────────────────────────────────────────────────────────
# 5b. Gap-enrichment — bouwspec per gap
# ─────────────────────────────────────────────────────────────
def _load_build_catalog() -> dict:
    if BUILD_CATALOG_FILE.exists():
        return json.loads(BUILD_CATALOG_FILE.read_text(encoding="utf-8"))
    return {}

_BUILD_CATALOG: dict = _load_build_catalog()

def enrich_gaps(gaps: List[str]) -> List[GapSpec]:
    """Verrijk LLM gap-teksten naar gestructureerde GapSpec met bouwvoorstel."""
    specs = []
    for gap_text in gaps:
        text_lower = gap_text.lower()

        # Zoek match in BUILD_CATALOG op trefwoorden
        match = None
        for entry in _BUILD_CATALOG.values():
            if any(kw.lower() in text_lower for kw in entry.get("keywords", [])):
                match = entry
                break

        if match:
            specs.append(GapSpec(
                description=gap_text,
                build_type=match["build_type"],
                target_domain=match["target_domain"],
                suggested_primitive=match["suggested_primitive"],
                api_hint=match["api_hint"],
            ))
        else:
            # Infereer build_type: is het betrokken domein al bekend in de registry?
            known_domain = next(
                (name for name in DOMAINS if name.lower() in text_lower), ""
            )
            build_type = "extend_server" if known_domain else "new_server"
            # Probeer primitief-naam te extraheren: woord vóór 'ontbreekt'
            words = gap_text.split()
            suggested = ""
            for i, w in enumerate(words):
                if "ontbreekt" in w.lower() and i > 0:
                    suggested = words[i - 1].strip("'\".,")
                    break

            specs.append(GapSpec(
                description=gap_text,
                build_type=build_type,
                target_domain=known_domain or "onbekend",
                suggested_primitive=suggested or "onbekend",
                api_hint="",
            ))

    return specs

# ─────────────────────────────────────────────────────────────
# 6. Logging
# ─────────────────────────────────────────────────────────────
def log_entry(
    session: str,
    vraag: str,
    result: OntledingResult,
    question_id: Optional[str] = None,
    category: Optional[str] = None,
    verify: Optional[VerifyResult] = None,
    gap_specs: Optional[List[GapSpec]] = None,
) -> None:
    entry = {
        "session": session,
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "model": _active_model_id,
        "question_id": question_id,
        "category": category,
        "question": vraag,
        "result": result.model_dump(),
    }
    if gap_specs:
        entry["gap_specs"] = [s.model_dump() for s in gap_specs]
    if verify is not None:
        entry["was_corrected"] = verify.was_corrected
        entry["corrections"] = verify.corrections
        entry["verified_result"] = verify.corrected.model_dump()
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

def print_result(
    result: OntledingResult,
    label: str = "",
    gap_specs: Optional[List[GapSpec]] = None,
) -> None:
    prefix = f" [{label}]" if label else ""
    print("─" * 70)
    print(f"Domeinen{prefix}: {', '.join(result.domains) if result.domains else '(geen)'}")
    print("Stappen:")
    for i, step in enumerate(result.steps, 1):
        ctx = ", ".join(step.context_used) if step.context_used else "geen"
        print(f"  {i}. [{step.domain}] {step.primitive}")
        print(f"     Context : {ctx}")
        print(f"     Params  : {step.parameters}")
        if step.output_as:
            print(f"     Output  → {step.output_as}")
    if not result.steps:
        print("  (geen stappen — zie uitleg)")
    print("─" * 70)
    if gap_specs:
        print("Gaps + bouwspec:")
        for spec in gap_specs:
            print(f"  ✗ {spec.description}")
            print(f"     Type    : {spec.build_type}")
            print(f"     Domein  : {spec.target_domain}")
            print(f"     Tool    : {spec.suggested_primitive}")
            if spec.api_hint:
                print(f"     API     : {spec.api_hint}")
        print("─" * 70)
    elif result.gaps:
        print("Gaps:")
        for gap in result.gaps:
            print(f"  ✗ {gap}")
        print("─" * 70)
    if result.explanation:
        print(f"Uitleg: {result.explanation}")
    print()

def print_verify(verify: VerifyResult) -> None:
    if not verify.was_corrected:
        print("  ✓ Verify: geen correcties\n")
        return
    print(f"  ✎ Verify: {len(verify.corrections)} correctie(s)")
    for c in verify.corrections:
        print(f"    - {c}")
    print_result(verify.corrected, label="na verify")

# ─────────────────────────────────────────────────────────────
# 7. Batch-modus
# ─────────────────────────────────────────────────────────────
def run_batch(session: str, testset_file: Path, use_verify: bool = False) -> None:
    if not testset_file.exists():
        print(f"Testset niet gevonden: {testset_file.resolve()}")
        sys.exit(1)

    with testset_file.open(encoding="utf-8") as f:
        items = json.load(f)

    total = len(items)
    print("Sage Ontleder — Batch modus")
    print(f"Sessie   : {session}")
    print(f"Verify   : {'aan' if use_verify else 'uit'}")
    print(f"Testset  : {testset_file.resolve()} ({total} vragen)")
    print(f"Log      : {LOG_FILE.resolve()}")
    print("─" * 70)

    counts = {"ok": 0, "fout": 0, "corrected": 0}
    for idx, item in enumerate(items, 1):
        qid = item.get("id", f"Q{idx}")
        vraag = item["question"]
        category = item.get("category", "?")

        print(f"[{idx}/{total}] {qid} ({category}): {vraag}")
        try:
            result = ontleed_vraag(vraag)
            gap_specs = enrich_gaps(result.gaps) if result.gaps else []
            verify = None
            if use_verify:
                verify = verify_ontleding(vraag, result)
                print_result(result, label="eerste pass", gap_specs=gap_specs)
                print_verify(verify)
                if verify.was_corrected:
                    counts["corrected"] += 1
            else:
                print_result(result, gap_specs=gap_specs)
            log_entry(session, vraag, result, question_id=qid, category=category, verify=verify, gap_specs=gap_specs)
            counts["ok"] += 1
        except Exception as e:
            print(f"  FOUT: {e}\n")
            counts["fout"] += 1

    print("─" * 70)
    print(f"Klaar. {counts['ok']} geslaagd, {counts['fout']} mislukt.", end="")
    if use_verify:
        print(f"  {counts['corrected']} gecorrigeerd door verify.")
    else:
        print()
    print(f"Resultaten in: {LOG_FILE.resolve()}")

# ─────────────────────────────────────────────────────────────
# 8. CLI
# ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Sage Ontleder CLI")
    parser.add_argument(
        "--session", "-s",
        default=None,
        help="Sessienaam of omschrijving (standaard: timestamp)"
    )
    parser.add_argument(
        "--batch", "-b",
        action="store_true",
        help=f"Verwerk alle vragen uit {TESTSET_FILE} automatisch"
    )
    parser.add_argument(
        "--testset", "-t",
        default=str(TESTSET_FILE),
        help=f"Pad naar testset JSON (standaard: {TESTSET_FILE})"
    )
    parser.add_argument(
        "--model", "-m",
        default="flash-lite",
        choices=list(MODELS.keys()),
        help=f"Model om te gebruiken: {', '.join(f'{k} ({v})' for k, v in MODELS.items())} (standaard: flash-lite)"
    )
    parser.add_argument(
        "--verify", "-v",
        action="store_true",
        help="Voer een tweede verify-pass uit na elke ontleding"
    )
    args = parser.parse_args()

    # Initialiseer agents met gekozen model
    global _agent, _verify_agent, _active_model_id
    _active_model_id = MODELS[args.model]
    _agent = make_agent(_active_model_id)
    _verify_agent = make_verify_agent(_active_model_id)

    session = args.session or datetime.now().strftime("%Y-%m-%d_%H-%M-%S")

    if args.batch:
        run_batch(session, Path(args.testset), use_verify=args.verify)
        return

    # Interactieve modus
    print("Sage Ontleder CLI — powered by Pydantic-AI")
    print(f"Gebruiker: {USER_CONTEXT['user_name']} ({USER_CONTEXT['mailbox_email']})")
    print(f"Sessie : {session}")
    print(f"Model  : {MODELS[args.model]}")
    print(f"Log    : {LOG_FILE.resolve()}")
    print("Typ 'stop' om te stoppen.\n")

    while True:
        try:
            vraag = input("Vraag: ").strip()
            if vraag.lower() in {"stop", "quit", "exit"}:
                break
            if not vraag:
                continue

            result = ontleed_vraag(vraag)
            gap_specs = enrich_gaps(result.gaps) if result.gaps else []
            verify = None
            if args.verify:
                verify = verify_ontleding(vraag, result)
                print_result(result, label="eerste pass", gap_specs=gap_specs)
                print_verify(verify)
            else:
                print_result(result, gap_specs=gap_specs)
            log_entry(session, vraag, result, verify=verify, gap_specs=gap_specs)

        except Exception as e:
            print(f"Fout: {e}\n")

if __name__ == "__main__":
    main()
