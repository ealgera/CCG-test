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
# 2. Domein-definities (later wordt dit je MCP-manifest)
# ─────────────────────────────────────────────────────────────
class Primitive(BaseModel):
    name: str
    description: str
    parameters: List[str] = Field(default_factory=list)

class Domain(BaseModel):
    name: str
    description: str
    context_vars: Dict[str, str] = Field(default_factory=dict)  # naam → waarde
    primitives: List[Primitive]

DOMAINS = {
    "Mail": Domain(
        name="Mail",
        description="Alles rond Gmail: zoeken, lezen, versturen, beantwoorden en beheren van e-mails en conversaties.",
        context_vars={
            "mailbox_email": USER_CONTEXT["mailbox_email"],
        },
        primitives=[
            Primitive(
                name="search_emails",
                description=(
                    "Zoek e-mails via Gmail query-syntax. "
                    "Ondersteunt: from:, to:, subject:, after:YYYY/MM/DD, before:YYYY/MM/DD, "
                    "is:unread, has:attachment, label:, in:inbox. "
                    "Geeft lijst van message IDs terug."
                ),
                parameters=["query"]
            ),
            Primitive(
                name="read_email",
                description=(
                    "Haal de volledige inhoud van één e-mail op: afzender, onderwerp, datum, body. "
                    "Vereist een message_id (verkregen via search_emails)."
                ),
                parameters=["message_id"]
            ),
            Primitive(
                name="send_email",
                description="Stuur een nieuwe e-mail. cc en bcc zijn optioneel.",
                parameters=["to", "subject", "body", "cc", "bcc"]
            ),
            Primitive(
                name="reply_email",
                description=(
                    "Beantwoord een bestaande e-mail binnen dezelfde thread. "
                    "Vereist het message_id van de te beantwoorden mail."
                ),
                parameters=["message_id", "body"]
            ),
            Primitive(
                name="trash_email",
                description=(
                    "Verplaats een e-mail naar de prullenbak (herstelbaar). "
                    "Gebruik dit voor 'verwijder' — niet permanent delete."
                ),
                parameters=["message_id"]
            ),
            Primitive(
                name="draft_email",
                description=(
                    "Maak een concept (draft) aan voor een e-mail zonder hem te versturen. "
                    "Gebruik dit voor: 'maak een concept', 'schrijf alvast een mail maar stuur nog niet'. "
                    "cc en bcc zijn optioneel."
                ),
                parameters=["to", "subject", "body", "cc", "bcc"]
            ),
            Primitive(
                name="archive_email",
                description=(
                    "Archiveer een e-mail: verwijdert hem uit de inbox maar behoudt hem wel. "
                    "Gebruik dit voor: 'archiveer', 'verplaats uit inbox', 'opruimen zonder verwijderen'. "
                    "Vereist een message_id (verkregen via search_emails)."
                ),
                parameters=["message_id"]
            ),
            Primitive(
                name="mark_email_read",
                description="Markeer een e-mail als gelezen of ongelezen.",
                parameters=["message_id", "read"]   # read: bool (true=gelezen)
            ),
            Primitive(
                name="search_threads",
                description=(
                    "Zoek conversaties (threads) op basis van Gmail query. "
                    "Gebruik dit voor vragen als 'toon me de conversatie met X' of "
                    "'hoe zag het mailverkeer met Y eruit'."
                ),
                parameters=["query"]
            ),
        ]
    ),

    "Agenda": Domain(
        name="Agenda",
        description="Alles rond Google Calendar: afspraken inzien, plannen, wijzigen of verwijderen.",
        context_vars={
            "calendar_id": USER_CONTEXT["calendar_id"],
        },
        primitives=[
            Primitive(
                name="list_events",
                description=(
                    "Haal alle afspraken op binnen een tijdsperiode. "
                    "Gebruik dit voor vragen als 'wat heb ik morgen', 'toon mijn week', "
                    "'heb ik iets gepland vrijdag'."
                ),
                parameters=["time_min", "time_max"]   # ISO 8601 datumstrings
            ),
            Primitive(
                name="search_events",
                description=(
                    "Zoek een afspraak op trefwoord (titel, beschrijving, locatie). "
                    "Optioneel te beperken tot een tijdsperiode."
                ),
                parameters=["query", "time_min", "time_max"]
            ),
            Primitive(
                name="create_event",
                description=(
                    "Maak een nieuwe afspraak aan met titel, begin- en eindtijd. "
                    "Beschrijving en locatie zijn optioneel. "
                    "recurrence: optioneel RRULE-string voor terugkerende afspraken, "
                    "bijv. 'RRULE:FREQ=WEEKLY;COUNT=6;BYDAY=MO' voor 6 wekelijkse maandagen. "
                    "reminders: optionele lijst van herinneringen, elk met method (popup/email) en minutes."
                ),
                parameters=["title", "start_time", "end_time", "description", "location", "recurrence", "reminders"]
            ),
            Primitive(
                name="quick_add_event",
                description=(
                    "Maak een afspraak op basis van een natuurlijke tekst, "
                    "bijv. 'Tandarts dinsdag 14 april om 10 uur' of tekst geëxtraheerd uit een e-mail. "
                    "Google Calendar parseert datum en tijd automatisch."
                ),
                parameters=["text"]
            ),
            Primitive(
                name="update_event",
                description=(
                    "Wijzig een bestaande afspraak (titel, tijd, locatie, beschrijving of herinnering). "
                    "Vereist event_id — gebruik search_events of list_events om dit op te halen. "
                    "Alle wijzigingsparameters zijn optioneel; alleen meegegeven velden worden aangepast. "
                    "reminders: optionele lijst van herinneringen, elk met method (popup/email) en minutes."
                ),
                parameters=["event_id", "title", "start_time", "end_time", "description", "location", "reminders"]
            ),
            Primitive(
                name="delete_event",
                description=(
                    "Verwijder een afspraak definitief. "
                    "Vereist event_id — gebruik search_events of list_events om dit op te halen."
                ),
                parameters=["event_id"]
            ),
        ]
    ),

    "Weer": Domain(
        name="Weer",
        description=(
            "Huidig weer, temperatuur, weersomstandigheden, "
            "meerdaagse en uurlijkse voorspellingen op een locatie."
        ),
        context_vars={
            "user_location": USER_CONTEXT["user_location"],
        },
        primitives=[
            Primitive(
                name="get_current_weather",
                description=(
                    "Haal het huidige weer op voor een locatie: temperatuur, gevoelstemperatuur, "
                    "weersomstandigheid (zonnig/bewolkt/regen/sneeuw), luchtvochtigheid en windsnelheid. "
                    "Gebruik dit voor: 'hoe warm is het', 'vriest het', 'regent het', 'is het bewolkt'. "
                    "Standaard locatie: user_location uit context."
                ),
                parameters=["location", "unit"]   # unit: celsius/fahrenheit
            ),
            Primitive(
                name="get_weather_forecast",
                description=(
                    "Haal de weersvoorspelling op voor de komende dagen (dagelijkse granulariteit). "
                    "Gebruik dit voor: 'wordt het morgen mooi weer', 'hoe is het weer deze week', "
                    "'goed weer voor een barbecue dit weekend'. "
                    "Standaard locatie: user_location uit context."
                ),
                parameters=["location", "days", "unit"]
            ),
            Primitive(
                name="get_hourly_forecast",
                description=(
                    "Haal de uurlijkse weersvoorspelling op voor de komende uren. "
                    "Gebruik dit voor vragen met uurlijkse precisie: "
                    "'gaat het binnen een uur regenen', 'hoe laat klaart het op', "
                    "'wat is het weer om 15:00'. "
                    "Standaard locatie: user_location uit context."
                ),
                parameters=["location", "hours", "unit"]
            ),
        ]
    ),

    "Newsfeeds": Domain(
        name="Newsfeeds",
        description=(
            "Lezen van en zoeken in RSS/Atom-nieuwsfeeds. "
            "Werkt met een abonnementenlijst van bekende feed-URL's. "
            "Data is gestructureerd: titel, publicatiedatum, auteur, samenvatting, link per artikel."
        ),
        context_vars={
            "rss_feeds": str(USER_CONTEXT["rss_feeds"]),
        },
        primitives=[
            Primitive(
                name="list_feeds",
                description=(
                    "Geef de lijst van alle geabonneerde RSS/Atom-feeds terug. "
                    "Gebruik dit voor: 'welke feeds volg ik', 'toon mijn abonnementen'."
                ),
                parameters=[]
            ),
            Primitive(
                name="get_entries",
                description=(
                    "Haal recente artikelen op uit één of alle feeds. "
                    "Optioneel te filteren op trefwoord en/of datum (since: ISO-datumstring). "
                    "Gebruik dit voor: 'wat is het laatste nieuws', 'artikelen van vandaag', "
                    "'nieuws over onderwerp X'."
                ),
                parameters=["feed_url", "keyword", "since", "max_results"]
            ),
            Primitive(
                name="search_entries",
                description=(
                    "Zoek in de volledige tekst van alle feed-artikelen op trefwoord. "
                    "Gebruik dit voor gerichte zoekopdrachten over alle feeds heen: "
                    "'zijn er artikelen over Python', 'nieuws over klimaat'."
                ),
                parameters=["query", "since", "max_results"]
            ),
            Primitive(
                name="add_feed",
                description=(
                    "Voeg een nieuwe RSS/Atom-feed toe aan de abonnementenlijst. "
                    "Gebruik dit voor: 'abonneer me op ...', 'voeg deze feed toe'."
                ),
                parameters=["feed_url", "label"]
            ),
            Primitive(
                name="remove_feed",
                description=(
                    "Verwijder een feed uit de abonnementenlijst. "
                    "Gebruik dit voor: 'verwijder de feed van ...', 'stop met volgen van ...'."
                ),
                parameters=["feed_url"]
            ),
        ]
    ),

    "Webscraping": Domain(
        name="Webscraping",
        description=(
            "Ophalen en extraheren van content van willekeurige webpagina's. "
            "Ad-hoc en URL-gebaseerd — voor publieke pagina's zonder login. "
            "Geeft ongestructureerde tekst terug (als markdown)."
        ),
        context_vars={},
        primitives=[
            Primitive(
                name="fetch_url",
                description=(
                    "Haal de volledige inhoud van een URL op en geef terug als markdown. "
                    "Gebruik dit voor: 'wat staat er op die pagina', 'haal de inhoud op van ...'."
                ),
                parameters=["url"]
            ),
            Primitive(
                name="extract_content",
                description=(
                    "Haal een specifiek element op van een webpagina op basis van een "
                    "natuurlijke beschrijving van wat je wilt extraheren. "
                    "Gebruik dit voor gerichte extractie: 'wat is de prijs', "
                    "'wat zijn de openingstijden', 'haal de tabel op'."
                ),
                parameters=["url", "instruction"]
            ),
            Primitive(
                name="search_web",
                description=(
                    "Zoek op het web naar een trefwoord of vraag en geef een lijst van relevante URL's "
                    "met titels en korte beschrijvingen terug. "
                    "Gebruik dit als je een URL nodig hebt die niet bekend is, "
                    "bijv. om een productpagina of websitepagina te vinden vóór fetch_url of extract_content."
                ),
                parameters=["query", "max_results"]
            ),
            Primitive(
                name="fetch_multiple_urls",
                description=(
                    "Haal meerdere URL's tegelijk op en geef per URL de markdown-content terug. "
                    "Gebruik dit wanneer een vorige stap een lijst van links oplevert die "
                    "allemaal ingelezen moeten worden."
                ),
                parameters=["urls"]
            ),
        ]
    ),

    "Plex": Domain(
        name="Plex",
        description=(
            "Vragen over artiesten, albums en tracks uit de Plex muziekverzameling. "
            "Werkt met de Plex Music library."
        ),
        context_vars={
            "plex_server":    USER_CONTEXT["plex_server"],
            "plex_libraries": str(USER_CONTEXT["plex_libraries"]),
        },
        primitives=[
            Primitive(
                name="search_artist",
                description=(
                    "Zoek een artiest in de collectie en geef basisinfo: "
                    "aanwezig ja/nee, aantal albums, genres. "
                    "Gebruik dit voor: 'ken ik Rainbow', 'zit David Bowie in mijn collectie'."
                ),
                parameters=["artist_name"]
            ),
            Primitive(
                name="get_artist_albums",
                description=(
                    "Geef alle albums van een specifieke artiest die aanwezig zijn in de collectie, "
                    "inclusief jaar van uitgave. "
                    "Gebruik dit voor: 'welke cd's heb ik van X', 'heb ik een album van Y'."
                ),
                parameters=["artist_name"]
            ),
            Primitive(
                name="get_artist_popular_tracks",
                description=(
                    "Geef de populairste / meest gespeelde tracks van een artiest in de collectie. "
                    "Gebruik dit voor: 'wat zijn de bekendste nummers van X', "
                    "'toon me de hits van Y'."
                ),
                parameters=["artist_name"]
            ),
            Primitive(
                name="get_album_tracks",
                description=(
                    "Haal alle tracks van een specifiek album op, inclusief tracknummer en duur. "
                    "Gebruik dit voor: 'welke nummers staan op album Z', 'track lijst van X'."
                ),
                parameters=["album_name", "artist_name"]   # artist_name optioneel bij unieke albumnaam
            ),
            Primitive(
                name="search_track",
                description=(
                    "Zoek een specifieke track in de collectie op naam. "
                    "Geeft terug: aanwezig ja/nee, artiest, album, duur. "
                    "Gebruik dit voor: 'heb ik het nummer X', 'zit track Y in mijn collectie'."
                ),
                parameters=["track_name", "artist_name"]   # artist_name optioneel
            ),
            Primitive(
                name="search_by_genre",
                description=(
                    "Zoek artiesten, albums of tracks op muziekgenre in de collectie. "
                    "Gebruik dit voor: 'welke jazz artiesten heb ik', 'toon rock albums', "
                    "'heb ik klassieke muziek'. "
                    "Maps op library.search(genre=..., libtype=...) in de Plex API."
                ),
                parameters=["genre", "libtype"]   # libtype: artist / album / track
            ),
            Primitive(
                name="get_recently_added",
                description=(
                    "Geef de meest recent aan de collectie toegevoegde items. "
                    "Gebruik dit voor: 'wat heb ik recent toegevoegd', 'nieuwe albums in mijn collectie'. "
                    "Maps op library.recentlyAdded() in de Plex API."
                ),
                parameters=["libtype", "maxresults"]   # libtype: artist / album / track; maxresults optioneel
            ),
            Primitive(
                name="search_music_library",
                description=(
                    "Algemene zoekopdracht binnen de muziekbibliotheek op artiest, album of track. "
                    "Gebruik dit alleen als de vraag niet specifiek genoeg is voor een gerichte primitief, "
                    "of als het type (artiest/album/track) onduidelijk is."
                ),
                parameters=["query", "libtype"]   # libtype: artist / album / track (optioneel)
            ),
        ]
    ),
}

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
    explanation: str = ""

class VerifyResult(BaseModel):
    corrected: OntledingResult
    was_corrected: bool
    corrections: List[str] = Field(default_factory=list)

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
# 6. Logging
# ─────────────────────────────────────────────────────────────
def log_entry(
    session: str,
    vraag: str,
    result: OntledingResult,
    question_id: Optional[str] = None,
    category: Optional[str] = None,
    verify: Optional[VerifyResult] = None,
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
    if verify is not None:
        entry["was_corrected"] = verify.was_corrected
        entry["corrections"] = verify.corrections
        entry["verified_result"] = verify.corrected.model_dump()
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

def print_result(result: OntledingResult, label: str = "") -> None:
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
            verify = None
            if use_verify:
                verify = verify_ontleding(vraag, result)
                print_result(result, label="eerste pass")
                print_verify(verify)
                if verify.was_corrected:
                    counts["corrected"] += 1
            else:
                print_result(result)
            log_entry(session, vraag, result, question_id=qid, category=category, verify=verify)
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
            verify = None
            if args.verify:
                verify = verify_ontleding(vraag, result)
                print_result(result, label="eerste pass")
                print_verify(verify)
            else:
                print_result(result)
            log_entry(session, vraag, result, verify=verify)

        except Exception as e:
            print(f"Fout: {e}\n")

if __name__ == "__main__":
    main()
