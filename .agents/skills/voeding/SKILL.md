---
name: voeding
description: Calorietracker — maaltijden, voedingsmiddelen, dagelijks overzicht, gewicht en rapporten via lokale REST API
domain: Voeding
api_type: REST (JSON)
base_url: http://127.0.0.1:8001
docs: http://127.0.0.1:8001/docs
---

# Voeding Skill — Calorietracker REST API

Deze skill beschrijft hoe het Voeding-domein werkt. Elke primitief wordt vertaald naar
een HTTP-call tegen de lokale calorietracker API.

## API

- **Base URL:** `http://127.0.0.1:8001`
- **Transport:** HTTP JSON (geen auth nodig — single-user lokale app)
- **Datumformaat:** `YYYY-MM-DD` (ISO 8601)
- **Bibliotheek:** `requests` (standaard Python HTTP client)

## Primitieven

### daily_summary

Dagelijks overzicht van calorieën, macro's, vezels, vocht en persoonlijke signalen.

**Parameters:**
- `date` (str, verplicht) — datum in YYYY-MM-DD formaat. Gebruik vandaag als niet gespecificeerd.

**API-call:**
```python
import requests
response = requests.get(
    "http://127.0.0.1:8001/api/v1/meals/summary/daily",
    params={"date": date}
)
return response.json()
```

**Return:** DailySummary object met: date, total_calories, total_protein, total_carbohydrates,
total_fat, total_fiber_grams, total_liquid_ml, daily_calorie_goal, remaining_calories,
goal_percentage, personal_signals (fiber/liquid/protein doelen), weekly_consistency, meals.

---

### list_meals

Haal maaltijden op, optioneel gefilterd op datumbereik.

**Parameters:**
- `date_from` (str, optioneel) — begindatum YYYY-MM-DD
- `date_to` (str, optioneel) — einddatum YYYY-MM-DD

**API-call:**
```python
import requests
params = {}
if date_from: params["date_from"] = date_from
if date_to: params["date_to"] = date_to
response = requests.get("http://127.0.0.1:8001/api/v1/meals/", params=params)
return response.json()
```

**Return:** Lijst van MealRead objecten met: id, date, time, category_id, name, notes, total_calories.

---

### search_food

Zoek voedingsmiddelen op naam of merk in de lokale database.

**Parameters:**
- `query` (str, verplicht) — zoekterm (naam of merk)

**API-call:**
```python
import requests
response = requests.get(
    "http://127.0.0.1:8001/api/v1/food-items/search/",
    params={"query": query, "limit": 10}
)
return response.json()
```

**Return:** Lijst van FoodItem objecten met: id, name, brand, unit, calories, protein,
carbohydrates, fat, fiber, sugar, salt, is_liquid.

---

### log_weight

Registreer een gewichtsmeting.

**Parameters:**
- `weight_kg` (float, verplicht) — gewicht in kilogram
- `log_date` (str, optioneel) — datum YYYY-MM-DD, standaard vandaag

**API-call:**
```python
import requests
from datetime import date
response = requests.post(
    "http://127.0.0.1:8001/api/v1/users/me/weight-logs",
    json={"weight_kg": weight_kg, "log_date": log_date or str(date.today())}
)
return response.json()
```

**Return:** WeightLog object met: id, user_id, weight_kg, log_date.

---

### get_weight_logs

Haal recente gewichtsmetingen op.

**Parameters:**
- `limit` (int, optioneel) — aantal metingen (standaard 30, max 180)

**API-call:**
```python
import requests
response = requests.get(
    "http://127.0.0.1:8001/api/v1/users/me/weight-logs",
    params={"limit": limit or 30}
)
return response.json()
```

**Return:** Lijst van WeightLog objecten (nieuwste eerst) met: id, weight_kg, log_date.

---

### get_trends

Haal trendrapport op: dagelijkse trends, gewichtstrends, weekgemiddelden, doelanalyse.

**Parameters:**
- `start_date` (str, verplicht) — begindatum YYYY-MM-DD
- `end_date` (str, verplicht) — einddatum YYYY-MM-DD

**API-call:**
```python
import requests
response = requests.get(
    "http://127.0.0.1:8001/api/v1/reports/trends",
    params={"start_date": start_date, "end_date": end_date}
)
return response.json()
```

**Return:** TrendReport met: daily_trends, weight_trends, consistency_score, weekly_averages,
calorie_goal_adherence, macro_goal_adherence.

---

### macro_report

Haal macronutrienten-balansrapport op: verdeling eiwit/koolhydraten/vet, suiker- en vetanalyse, vezelinname.

**Parameters:**
- `start_date` (str, verplicht) — begindatum YYYY-MM-DD
- `end_date` (str, verplicht) — einddatum YYYY-MM-DD

**API-call:**
```python
import requests
response = requests.get(
    "http://127.0.0.1:8001/api/v1/reports/macro-balance",
    params={"start_date": start_date, "end_date": end_date}
)
return response.json()
```

**Return:** MacroBalanceReport met: balance (protein/carbs/fat percentages vs targets),
sugar_analysis, fat_analysis, fiber_intake.

## Foutafhandeling

- **Server niet bereikbaar** → `requests.ConnectionError` → "Calorietracker server niet bereikbaar op http://127.0.0.1:8001"
- **404** → endpoint niet gevonden (API versie mismatch)
- **422** → validatiefout (ongeldige parameters)
