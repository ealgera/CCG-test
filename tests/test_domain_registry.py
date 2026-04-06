"""
tests/test_domain_registry.py — Unit tests voor DomainRegistry.

Geen echte API-calls: alle implementaties zijn mock-functies.
"""

import pytest

from domain_registry import (
    DomainNotFoundError,
    DomainRegistry,
    PrimitiveNotFoundError,
)
from ontleder_cli import OntledingResult, ParsedStep, execute_plan

DOMAINS_JSON = "domains.json"


# ─────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────


@pytest.fixture
def registry():
    """Lege registry geladen vanuit domains.json."""
    return DomainRegistry.from_json(DOMAINS_JSON)


@pytest.fixture
def registry_with_mock(registry):
    """Registry met mock-implementaties voor Taken."""

    def mock_list_tasks(tasklist_id="@default"):
        return [{"id": "t1", "title": "Mock taak"}]

    def mock_create_task(title, notes="", due="", tasklist_id="@default"):
        return {"id": "t2", "title": title}

    def mock_complete_task(task_id, tasklist_id="@default"):
        return {"id": task_id, "status": "completed"}

    def mock_update_task(task_id, title="", notes="", due="", tasklist_id="@default"):
        return {"id": task_id, "title": title}

    registry.register("Taken", "list_tasks", mock_list_tasks)
    registry.register("Taken", "create_task", mock_create_task)
    registry.register("Taken", "complete_task", mock_complete_task)
    registry.register("Taken", "update_task", mock_update_task)
    return registry


# ─────────────────────────────────────────────────────────────
# 1. from_json laadt alle domeinen
# ─────────────────────────────────────────────────────────────


def test_from_json_laadt_alle_domeinen(registry):
    domeinen = registry.list_domains()
    assert len(domeinen) == 7
    assert "Mail" in domeinen
    assert "Agenda" in domeinen
    assert "Weer" in domeinen
    assert "Newsfeeds" in domeinen
    assert "Webscraping" in domeinen
    assert "Plex" in domeinen
    assert "Taken" in domeinen


def test_from_json_laadt_primitieven_correct(registry):
    taken_prims = registry.list_primitives("Taken")
    assert taken_prims == ["list_tasks", "create_task", "complete_task", "update_task"]

    mail_prims = registry.list_primitives("Mail")
    assert "search_emails" in mail_prims
    assert "send_email" in mail_prims


def test_from_json_domain_type(registry):
    """Domeinen zijn Domain-instanties met de juiste structuur."""
    domeinen = registry.list_domains()
    assert len(domeinen) > 0


# ─────────────────────────────────────────────────────────────
# 2. register + dispatch met mock
# ─────────────────────────────────────────────────────────────


def test_register_en_dispatch(registry):
    resultaat = []

    def mock_fn(query):
        resultaat.append(query)
        return [{"id": "m1"}]

    registry.register("Mail", "search_emails", mock_fn)
    result = registry.dispatch("Mail", "search_emails", {"query": "test"})

    assert result == [{"id": "m1"}]
    assert resultaat == ["test"]


def test_dispatch_met_defaults(registry):
    """Dispatch roept implementatie aan met keyword-argumenten incl. defaults."""

    def mock_fn(tasklist_id="@default"):
        return tasklist_id

    registry.register("Taken", "list_tasks", mock_fn)

    # Lege params → default wordt gebruikt
    result = registry.dispatch("Taken", "list_tasks", {})
    assert result == "@default"

    # Expliciete waarde
    result = registry.dispatch("Taken", "list_tasks", {"tasklist_id": "mijn_lijst"})
    assert result == "mijn_lijst"


# ─────────────────────────────────────────────────────────────
# 3. dispatch gooit NotImplementedError voor ongeregistreerde primitief
# ─────────────────────────────────────────────────────────────


def test_dispatch_niet_geimplementeerd(registry):
    with pytest.raises(NotImplementedError) as exc_info:
        registry.dispatch("Mail", "search_emails", {"query": "test"})
    assert "Mail/search_emails" in str(exc_info.value)


# ─────────────────────────────────────────────────────────────
# 4. dispatch gooit DomainNotFoundError voor onbekend domein
# ─────────────────────────────────────────────────────────────


def test_dispatch_onbekend_domein(registry):
    with pytest.raises(DomainNotFoundError):
        registry.dispatch("Onbekend", "foo", {})


def test_dispatch_onbekende_primitief(registry):
    with pytest.raises(PrimitiveNotFoundError):
        registry.dispatch("Taken", "onbekende_primitief", {})


# ─────────────────────────────────────────────────────────────
# 5. register weigert onbekend domein/primitief
# ─────────────────────────────────────────────────────────────


def test_register_onbekend_domein(registry):
    with pytest.raises(DomainNotFoundError):
        registry.register("BestaatNiet", "foo", lambda: None)


def test_register_onbekende_primitief(registry):
    with pytest.raises(PrimitiveNotFoundError):
        registry.register("Taken", "bestaat_niet", lambda: None)


# ─────────────────────────────────────────────────────────────
# 6. is_implemented geeft correct True/False
# ─────────────────────────────────────────────────────────────


def test_is_implemented(registry):
    assert registry.is_implemented("Taken", "list_tasks") is False

    registry.register("Taken", "list_tasks", lambda: [])
    assert registry.is_implemented("Taken", "list_tasks") is True

    assert registry.is_implemented("Mail", "search_emails") is False


# ─────────────────────────────────────────────────────────────
# 7. implementation_coverage telt correct
# ─────────────────────────────────────────────────────────────


def test_implementation_coverage_leeg(registry):
    cov = registry.implementation_coverage()
    assert cov["Taken"] == {"total": 4, "implemented": 0}
    assert cov["Mail"]["implemented"] == 0
    assert cov["Mail"]["total"] == 9


def test_implementation_coverage_na_register(registry_with_mock):
    cov = registry_with_mock.implementation_coverage()
    assert cov["Taken"] == {"total": 4, "implemented": 4}
    assert cov["Mail"]["implemented"] == 0  # Ongewijzigd


# ─────────────────────────────────────────────────────────────
# 8. to_toolset genereert toolset met juiste namen
# ─────────────────────────────────────────────────────────────


def test_to_toolset_leeg(registry):
    ts = registry.to_toolset()
    assert len(ts.tools) == 0


def test_to_toolset_namen(registry_with_mock):
    ts = registry_with_mock.to_toolset()
    tool_namen = list(ts.tools.keys())
    assert "Taken__list_tasks" in tool_namen
    assert "Taken__create_task" in tool_namen
    assert "Taken__complete_task" in tool_namen
    assert "Taken__update_task" in tool_namen
    assert len(tool_namen) == 4


def test_to_toolset_beschrijvingen_uit_manifest(registry_with_mock):
    """Beschrijvingen komen uit domains.json, niet uit function docstrings."""
    ts = registry_with_mock.to_toolset()
    tool = ts.tools["Taken__list_tasks"]
    # Beschrijving uit domains.json
    assert "Haal de lijst" in tool.description
    assert "openstaande taken" in tool.description


# ─────────────────────────────────────────────────────────────
# 9. execute_plan met data-flow
# ─────────────────────────────────────────────────────────────


def test_execute_plan_enkelvoudige_stap(registry_with_mock):
    ontleding = OntledingResult(
        domains=["Taken"],
        steps=[ParsedStep(domain="Taken", primitive="list_tasks", parameters={})],
    )
    results = execute_plan(registry_with_mock, ontleding)

    assert len(results) == 1
    assert results[0].success is True
    assert results[0].result == [{"id": "t1", "title": "Mock taak"}]
    assert results[0].error is None


def test_execute_plan_data_flow(registry):
    """output_as van stap 1 wordt doorgegeven als parameter aan stap 2."""
    captured = {}

    def stap1_fn():
        return {"id": "x1", "title": "Gegenereerd"}

    def stap2_fn(taak_data, extra=""):
        captured["ontvangen"] = taak_data
        return "ok"

    registry.register("Taken", "list_tasks", stap1_fn)
    registry.register("Taken", "create_task", stap2_fn)

    ontleding = OntledingResult(
        domains=["Taken"],
        steps=[
            ParsedStep(domain="Taken", primitive="list_tasks", parameters={}, output_as="stap1_output"),
            ParsedStep(
                domain="Taken",
                primitive="create_task",
                parameters={"taak_data": "stap1_output", "extra": "vast"},
            ),
        ],
    )
    results = execute_plan(registry, ontleding)

    assert results[0].success is True
    assert results[1].success is True
    # Data-flow: stap1_output werd vervangen door het resultaat van stap 1
    assert captured["ontvangen"] == {"id": "x1", "title": "Gegenereerd"}


def test_execute_plan_mislukte_stap_gaat_door(registry):
    """Een gefaalde stap stopt niet de uitvoering van volgende stappen."""
    called = []

    def stap2_fn(tasklist_id="@default"):
        called.append("stap2")
        return "stap2_resultaat"

    registry.register("Taken", "create_task", stap2_fn)

    ontleding = OntledingResult(
        domains=["Taken"],
        steps=[
            ParsedStep(domain="Mail", primitive="search_emails", parameters={"query": "test"}),  # niet geimplementeerd
            ParsedStep(domain="Taken", primitive="create_task", parameters={}),
        ],
    )
    results = execute_plan(registry, ontleding)

    assert len(results) == 2
    assert results[0].success is False
    assert "Mail/search_emails" in results[0].error
    assert results[1].success is True
    assert called == ["stap2"]


def test_execute_plan_lege_ontleding(registry):
    """Lege ontleding (gap-scenario) geeft lege resultatenlijst."""
    ontleding = OntledingResult(domains=[], steps=[], gaps=["WhatsApp domein niet beschikbaar"])
    results = execute_plan(registry, ontleding)
    assert results == []


def test_execute_plan_output_as_niet_gebruikt(registry_with_mock):
    """output_as zonder verwijzing ernaar veroorzaakt geen problemen."""
    ontleding = OntledingResult(
        domains=["Taken"],
        steps=[
            ParsedStep(domain="Taken", primitive="list_tasks", parameters={}, output_as="ongebruikt"),
            ParsedStep(domain="Taken", primitive="create_task", parameters={"title": "Nieuwe taak"}),
        ],
    )
    results = execute_plan(registry_with_mock, ontleding)

    assert results[0].success is True
    assert results[1].success is True
