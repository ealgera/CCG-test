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
    assert len(domeinen) == 9
    assert "Mail" in domeinen
    assert "Agenda" in domeinen
    assert "Weer" in domeinen
    assert "Newsfeeds" in domeinen
    assert "Webscraping" in domeinen
    assert "Plex" in domeinen
    assert "Taken" in domeinen
    assert "Documenten" in domeinen
    assert "Voeding" in domeinen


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


# ─────────────────────────────────────────────────────────────
# 10. Skill-registratie en dispatch
# ─────────────────────────────────────────────────────────────


@pytest.fixture
def skill_path(tmp_path):
    """Maak een tijdelijke SKILL.md aan."""
    skill_md = tmp_path / "SKILL.md"
    skill_md.write_text(
        "---\nname: documenten\ndescription: test skill\n---\n\nMock skill voor tests.",
        encoding="utf-8",
    )
    return skill_md


@pytest.fixture
def registry_with_skill(registry, skill_path, monkeypatch):
    """Registry met Documenten-skill (gemockte handlers)."""
    # Mock de skill-handlers zodat er geen echte PDF-verwerking nodig is
    import domain_registry

    original_make = domain_registry._make_skill_handler

    def mock_make_handler(sp, domain, primitive):
        def handler(**params):
            return {"skill": True, "domain": domain, "primitive": primitive, "params": params}
        return handler

    monkeypatch.setattr(domain_registry, "_make_skill_handler", mock_make_handler)
    registry.register_skill("Documenten", skill_path)
    monkeypatch.setattr(domain_registry, "_make_skill_handler", original_make)
    return registry


def test_register_skill_registreert_alle_primitieven(registry, skill_path, monkeypatch):
    """register_skill() registreert alle 4 Documenten-primitieven als is_implemented."""
    import domain_registry

    def mock_make(sp, domain, primitive):
        return lambda **p: None

    monkeypatch.setattr(domain_registry, "_make_skill_handler", mock_make)
    registry.register_skill("Documenten", skill_path)

    for prim in ["extract_text", "extract_tables", "summarize_document", "find_in_document"]:
        assert registry.is_implemented("Documenten", prim) is True


def test_register_skill_onbekend_domein(registry, skill_path):
    """register_skill() weigert een onbekend domein."""
    with pytest.raises(DomainNotFoundError):
        registry.register_skill("BestaatNiet", skill_path)


def test_register_skill_ongeldig_pad(registry, tmp_path):
    """register_skill() weigert een niet-bestaand pad."""
    with pytest.raises(FileNotFoundError):
        registry.register_skill("Documenten", tmp_path / "bestaat_niet.md")


def test_dispatch_skill_extract_text(registry_with_skill):
    """Dispatch via Skill-handler levert het verwachte resultaat."""
    result = registry_with_skill.dispatch(
        "Documenten", "extract_text", {"file_path": "/tmp/test.pdf"}
    )
    assert result["skill"] is True
    assert result["domain"] == "Documenten"
    assert result["primitive"] == "extract_text"
    assert result["params"]["file_path"] == "/tmp/test.pdf"


def test_dispatch_skill_find_in_document(registry_with_skill):
    """Dispatch via Skill-handler voor find_in_document."""
    result = registry_with_skill.dispatch(
        "Documenten", "find_in_document", {"file_path": "/tmp/test.pdf", "query": "opzegtermijn"}
    )
    assert result["primitive"] == "find_in_document"
    assert result["params"]["query"] == "opzegtermijn"


def test_skill_en_callable_naast_elkaar(registry_with_skill):
    """Skills en callables werken naast elkaar in dezelfde registry."""
    # Taken als callable
    def mock_list(tasklist_id="@default"):
        return [{"id": "t1"}]

    registry_with_skill.register("Taken", "list_tasks", mock_list)

    # Dispatch callable
    taken_result = registry_with_skill.dispatch("Taken", "list_tasks", {})
    assert taken_result == [{"id": "t1"}]

    # Dispatch skill
    doc_result = registry_with_skill.dispatch(
        "Documenten", "extract_text", {"file_path": "/tmp/test.pdf"}
    )
    assert doc_result["skill"] is True


def test_implementation_coverage_met_skill(registry_with_skill):
    """implementation_coverage() telt Skill-primitieven mee."""
    cov = registry_with_skill.implementation_coverage()
    assert cov["Documenten"] == {"total": 4, "implemented": 4}
    assert cov["Taken"]["implemented"] == 0  # Geen callables geregistreerd


def test_to_toolset_met_skill(registry_with_skill):
    """to_toolset() bevat Skill-primitieven met juiste namen."""
    ts = registry_with_skill.to_toolset()
    tool_namen = list(ts.tools.keys())
    assert "Documenten__extract_text" in tool_namen
    assert "Documenten__extract_tables" in tool_namen
    assert "Documenten__summarize_document" in tool_namen
    assert "Documenten__find_in_document" in tool_namen


# ─────────────────────────────────────────────────────────────
# 11. Voeding Skill-registratie
# ─────────────────────────────────────────────────────────────


@pytest.fixture
def registry_with_voeding_skill(registry, skill_path, monkeypatch):
    """Registry met Voeding-skill (gemockte handlers)."""
    import domain_registry

    def mock_make_handler(sp, domain, primitive):
        def handler(**params):
            return {"skill": True, "domain": domain, "primitive": primitive, "params": params}
        return handler

    monkeypatch.setattr(domain_registry, "_make_skill_handler", mock_make_handler)
    registry.register_skill("Voeding", skill_path)
    return registry


def test_register_voeding_skill_alle_primitieven(registry_with_voeding_skill):
    """Voeding-skill registreert alle 7 primitieven."""
    for prim in [
        "daily_summary", "list_meals", "search_food", "log_weight",
        "get_weight_logs", "get_trends", "macro_report",
    ]:
        assert registry_with_voeding_skill.is_implemented("Voeding", prim) is True


def test_dispatch_voeding_daily_summary(registry_with_voeding_skill):
    """Dispatch via Voeding Skill-handler werkt."""
    result = registry_with_voeding_skill.dispatch(
        "Voeding", "daily_summary", {"date": "2026-04-07"}
    )
    assert result["skill"] is True
    assert result["primitive"] == "daily_summary"
    assert result["params"]["date"] == "2026-04-07"


def test_voeding_coverage(registry_with_voeding_skill):
    """Coverage telt Voeding-primitieven mee."""
    cov = registry_with_voeding_skill.implementation_coverage()
    assert cov["Voeding"] == {"total": 7, "implemented": 7}
