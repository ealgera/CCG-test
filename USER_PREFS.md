---
naam: Eric
locatie: Amsterdam
emailadres: eric@example.com
calendar_id: primary
plex_server: http://localhost:32400
plex_bibliotheek: MyMusic
rss_feeds:
  - https://feeds.nos.nl/nosnieuwsalgemeen
  - https://hnrss.org/frontpage
---

# Gebruikersvoorkeuren — Sage

Dit bestand bevat de persoonlijke context die Sage gebruikt bij het ontleden van vragen.
Pas de waarden in het YAML-blok hierboven (tussen de `---` regels) aan naar je eigen gegevens.

## Velden

| Veld | Omschrijving | Voorbeeld |
|---|---|---|
| `naam` | Voornaam van de gebruiker | Eric |
| `locatie` | Standaardlocatie voor weervragen | Amsterdam |
| `emailadres` | Primair Gmail-adres | eric@example.com |
| `calendar_id` | Google Calendar ID (meestal `primary`) | primary |
| `plex_server` | URL van de Plex-server (incl. poort) | http://localhost:32400 |
| `plex_bibliotheek` | Naam van de muziekbibliotheek in Plex | MyMusic |
| `rss_feeds` | Lijst van geabonneerde RSS/Atom-feed-URL's | zie voorbeeld |

## Toekomstige velden (nog niet actief)

Bij het toevoegen van nieuwe domeinen worden hier velden bijgezet, bijvoorbeeld:
- `todoist_project`: standaard project voor nieuwe taken
- `obsidian_vault`: pad naar de Obsidian-kluis
- `slack_workspace`: standaard Slack-workspace
