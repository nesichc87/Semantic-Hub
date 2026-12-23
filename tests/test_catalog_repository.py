from datetime import datetime, timedelta, timezone

import pytest

from app.catalog.repository import CatalogConflictError, SourceCatalog


START = datetime(2026, 11, 26, 8, 0, tzinfo=timezone.utc)


class StepClock:
    """Returns START, START + 1 min, START + 2 min, ..."""

    def __init__(self):
        self.calls = 0

    def __call__(self) -> datetime:
        value = START + timedelta(minutes=self.calls)
        self.calls += 1
        return value



def make_catalog(engine, reserved_prefixes=()):
    return SourceCatalog(engine, reserved_prefixes=reserved_prefixes, clock=StepClock())


def rdf_entry(source_id="example", prefix="ex:"):
    return {
        "type": "rdf",
        "config": {
            "id": source_id,
            "prefix": prefix,
            "namespace": "https://example.org/vocab/",
            "locations": ["https://example.org/vocab.ttl"],
            "format": "turtle",
        },
    }


def test_add_stores_proposed_source_with_config_as_given(engine):
    catalog = make_catalog(engine)
    entry = rdf_entry()

    record = catalog.add(entry, license="CC BY 4.0")

    assert record.id == "example"
    assert record.type == "rdf"
    assert record.config == entry["config"]
    assert record.prefixes == ["ex:"]
    assert record.status == "proposed"
    assert record.status_reason is None
    assert record.license == "CC BY 4.0"
    assert record.created_at == START
    assert record.updated_at == START
    assert catalog.get("example") == record


def test_xsd_source_has_main_and_import_prefixes(engine):
    record = make_catalog(engine).add(
        {
            "type": "xsd",
            "config": {
                "id": "main",
                "prefix": "m:",
                "location": "https://example.org/main.xsd",
                "import_prefixes": {"urn:units": "u:"},
            },
        }
    )

    assert record.prefixes == ["m:", "u:"]


def test_sources_are_stored_and_listed_in_order(engine):
    make_catalog(engine).add(rdf_entry("first", "a:"))
    make_catalog(engine).add(rdf_entry("second", "b:"))

    assert [record.id for record in make_catalog(engine).list_sources()] == ["first", "second"]
    assert make_catalog(engine).get("missing") is None


def test_duplicate_source_id_is_conflict(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("example", "a:"))

    with pytest.raises(CatalogConflictError):
        catalog.add(rdf_entry("example", "b:"))


@pytest.mark.parametrize("prefix", ["qudt:unit:", "qudt:", "qudt:unit:x:"])
def test_overlapping_prefix_is_conflict(engine, prefix):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("units", "qudt:unit:"))

    with pytest.raises(CatalogConflictError):
        catalog.add(rdf_entry("other", prefix))
    assert [record.id for record in catalog.list_sources()] == ["units"]


def test_non_overlapping_prefix_is_accepted(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("units", "qudt:unit:"))

    catalog.add(rdf_entry("kinds", "qudt:quantitykind:"))

    assert len(catalog.list_sources()) == 2


@pytest.mark.parametrize("prefix", ["kbl:", "kb", "kbl:x:"])
def test_reserved_prefix_is_conflict(engine, prefix):
    catalog = make_catalog(engine, reserved_prefixes=["kbl:"])

    with pytest.raises(CatalogConflictError):
        catalog.add(rdf_entry("other", prefix))


@pytest.mark.parametrize(
    "entry",
    [
        {"type": "sparql", "config": rdf_entry()["config"]},
        {"type": "rdf", "config": {**rdf_entry()["config"], "prefix": ""}},
    ],
)
def test_invalid_entry_is_rejected_and_not_stored(engine, entry):
    catalog = make_catalog(engine)

    with pytest.raises(ValueError):
        catalog.add(entry)
    assert catalog.list_sources() == []


def test_set_status_updates_status_reason_and_time(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())

    record = catalog.set_status("example", "rejected", reason="License unclear")

    assert record.status == "rejected"
    assert record.status_reason == "License unclear"
    assert record.updated_at == START + timedelta(minutes=1)
    assert catalog.get("example").status == "rejected"


@pytest.mark.parametrize("source_id, status", [("example", "unknown"), ("missing", "active")])
def test_set_status_rejects_unknown_status_or_source(engine, source_id, status):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())

    with pytest.raises(ValueError):
        catalog.set_status(source_id, status)

@pytest.mark.parametrize(
    "path",
    [
        ["approved", "loading", "active"],
        ["approved", "loading", "error", "loading", "active"],
        ["approved", "loading", "active", "loading", "active", "disabled"],
        ["approved", "disabled", "approved"],
        ["rejected"],
    ],
)
def test_allowed_status_transitions(engine, path):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())

    for status in path:
        catalog.set_status("example", status)

    assert catalog.get("example").status == path[-1]


@pytest.mark.parametrize(
    "path",
    [
        ["active"],
        ["loading"],
        ["approved", "active"],
        ["approved", "approved"],
        ["rejected", "approved"],
    ],
)
def test_disallowed_status_transition_is_rejected(engine, path):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())
    for status in path[:-1]:
        catalog.set_status("example", status)
    before = catalog.get("example").status

    with pytest.raises(ValueError):
        catalog.set_status("example", path[-1])
    assert catalog.get("example").status == before

def test_reserved_source_id_is_conflict(engine):
    catalog = SourceCatalog(engine, reserved_ids=["kbl"])

    with pytest.raises(CatalogConflictError):
        catalog.add(rdf_entry("kbl", "x:"))
    assert catalog.list_sources() == []

def test_record_and_list_loads_newest_first(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())

    catalog.record_load(
        "example",
        started_at=START,
        finished_at=START + timedelta(seconds=2),
        outcome="ok",
        message="3 concepts",
        from_cache=True,
    )
    catalog.record_load(
        "example",
        started_at=START + timedelta(minutes=5),
        finished_at=START + timedelta(minutes=5, seconds=1),
        outcome="error",
        message="FetchError: HTTP 404",
        from_cache=False,
    )

    loads = catalog.list_loads("example")
    assert [(load.outcome, load.message, load.from_cache) for load in loads] == [
        ("error", "FetchError: HTTP 404", False),
        ("ok", "3 concepts", True),
    ]
    assert loads[1].started_at == START
    assert loads[1].finished_at == START + timedelta(seconds=2)


@pytest.mark.parametrize("source_id, outcome", [("missing", "ok"), ("example", "maybe")])
def test_record_load_rejects_unknown_source_or_outcome(engine, source_id, outcome):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())

    with pytest.raises(ValueError):
        catalog.record_load(
            source_id,
            started_at=START,
            finished_at=START,
            outcome=outcome,
            message="",
            from_cache=False,
        )
    assert catalog.list_loads("example") == []


def test_approve_sets_status_and_license(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry(), license="unclear")

    record = catalog.approve("example", "CC BY 4.0")

    assert record.status == "approved"
    assert record.license == "CC BY 4.0"
    assert record.updated_at > record.created_at
    assert catalog.get("example") == record


def test_approve_re_enables_disabled_source_and_clears_reason(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry())
    catalog.set_status("example", "approved")
    catalog.set_status("example", "disabled", "Paused by admin")

    record = catalog.approve("example", "MIT")

    assert record.status == "approved"
    assert record.status_reason is None


def test_approve_from_wrong_status_keeps_license(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry(), license="unclear")
    catalog.set_status("example", "rejected", "Duplicate")

    with pytest.raises(ValueError, match="Status change not allowed"):
        catalog.approve("example", "CC BY 4.0")

    stored = catalog.get("example")
    assert stored.status == "rejected"
    assert stored.license == "unclear"


def test_approve_unknown_source_raises(engine):
    catalog = make_catalog(engine)

    with pytest.raises(ValueError, match="Unknown source ID"):
        catalog.approve("missing", "MIT")


def test_add_stores_proposer(engine):
    catalog = make_catalog(engine)

    record = catalog.add(rdf_entry(), proposed_by="alice")

    assert record.proposed_by == "alice"
    assert catalog.get("example").proposed_by == "alice"


def test_add_without_proposer_stores_none(engine):
    catalog = make_catalog(engine)

    assert catalog.add(rdf_entry()).proposed_by is None


def test_conflicts_is_empty_for_a_new_entry(engine):
    assert make_catalog(engine).conflicts(rdf_entry()) == []


def test_conflicts_lists_existing_id_and_overlapping_prefix_without_storing(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("example", "ex:"))

    conflicts = catalog.conflicts(rdf_entry("example", "ex:sub:"))

    assert conflicts == [
        "Source ID already exists: example",
        "Prefix 'ex:sub:' overlaps with 'ex:' (example)",
    ]
    assert [record.id for record in catalog.list_sources()] == ["example"]


def test_conflicts_lists_reserved_id_and_prefix(engine):
    catalog = SourceCatalog(engine, reserved_prefixes=["kbl:"], reserved_ids=["kbl"])

    assert catalog.conflicts(rdf_entry("kbl", "kbl:")) == [
        "Source ID is reserved: kbl",
        "Prefix 'kbl:' overlaps with 'kbl:' (reserved)",
    ]


def test_conflicts_rejects_invalid_entry(engine):
    with pytest.raises(ValueError):
        make_catalog(engine).conflicts({"type": "rdf", "config": {}})


def test_add_approved_stores_approved_source_in_one_step(engine):
    catalog = make_catalog(engine)

    record = catalog.add(rdf_entry(), license="CC BY 4.0", proposed_by="admin", approved=True)

    assert record.status == "approved"
    assert record.status_reason is None
    assert record.license == "CC BY 4.0"
    assert record.proposed_by == "admin"
    assert record.updated_at == START
    assert catalog.get("example") == record


def test_add_approved_without_license_is_rejected_and_not_stored(engine):
    catalog = make_catalog(engine)

    with pytest.raises(ValueError, match="license"):
        catalog.add(rdf_entry(), approved=True)

    assert catalog.get("example") is None


def table_entry(source_id, prefix, sheet=None):
    config = {
        "id": source_id,
        "prefix": prefix,
        "location": "https://example.org/units.xlsx",
        "format": "xlsx",
        "columns": {"id": "Code"},
    }
    if sheet is not None:
        config["sheet"] = sheet
    return {"type": "table", "config": config}


def test_duplicates_is_empty_for_a_new_location(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("first", "a:"))
    other = rdf_entry("second", "b:")
    other["config"]["locations"] = ["https://example.org/other.ttl"]

    assert catalog.duplicates(other) == []


def test_duplicates_lists_sources_with_the_same_location_without_storing(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("first", "a:"))

    assert catalog.duplicates(rdf_entry("second", "b:")) == [
        "Location 'https://example.org/vocab.ttl' is already used by source 'first'",
    ]
    assert [record.id for record in catalog.list_sources()] == ["first"]


def test_duplicates_ignore_the_source_itself_and_rejected_sources(engine):
    catalog = make_catalog(engine)
    catalog.add(rdf_entry("first", "a:"))
    catalog.add(rdf_entry("second", "b:"))
    catalog.set_status("first", "rejected")

    assert catalog.duplicates(rdf_entry("second", "b:")) == []


def test_duplicates_of_tables_compare_location_and_sheet(engine):
    catalog = make_catalog(engine)
    catalog.add(table_entry("units", "u:", sheet="Units"))
    catalog.add(table_entry("first_sheet", "f:"))

    assert catalog.duplicates(table_entry("kinds", "k:", sheet="Kinds")) == []
    assert catalog.duplicates(table_entry("copy", "c:", sheet="Units")) == [
        "Location 'https://example.org/units.xlsx', sheet 'Units', is already used by source 'units'",
    ]
    assert catalog.duplicates(table_entry("other", "o:")) == [
        "Location 'https://example.org/units.xlsx' is already used by source 'first_sheet'",
    ]


def test_duplicates_rejects_invalid_entry(engine):
    with pytest.raises(ValueError):
        make_catalog(engine).duplicates({"type": "rdf", "config": {}})


STATUS_STEPS = {
    "proposed": [],
    "approved": ["approved"],
    "loading": ["approved", "loading"],
    "active": ["approved", "loading", "active"],
    "error": ["approved", "loading", "error"],
    "disabled": ["approved", "disabled"],
    "rejected": ["rejected"],
}


def add_with_status(catalog, status, source_id="example", prefix="ex:"):
    """Add a source, move it to a status and record one load attempt."""
    catalog.add(rdf_entry(source_id, prefix))
    for step in STATUS_STEPS[status]:
        catalog.set_status(source_id, step)
    catalog.record_load(source_id, START, START, "ok", "concepts: 1", from_cache=False)


@pytest.mark.parametrize("status", ["disabled", "rejected"])
def test_delete_removes_source_and_load_attempts(engine, status):
    catalog = make_catalog(engine)
    add_with_status(catalog, status)
    add_with_status(catalog, status, "other", "other:")

    catalog.delete("example")

    assert catalog.get("example") is None
    assert catalog.list_loads("example") == []
    assert [record.id for record in catalog.list_sources()] == ["other"]
    assert len(catalog.list_loads("other")) == 1


def test_deleted_source_id_and_prefix_can_be_used_again(engine):
    catalog = make_catalog(engine)
    add_with_status(catalog, "disabled")

    catalog.delete("example")
    record = catalog.add(rdf_entry())

    assert record.status == "proposed"
    assert catalog.list_loads("example") == []


@pytest.mark.parametrize("status", ["proposed", "approved", "loading", "active", "error"])
def test_delete_is_refused_in_other_statuses(engine, status):
    catalog = make_catalog(engine)
    add_with_status(catalog, status)

    with pytest.raises(ValueError, match=f"cannot be deleted in status {status}"):
        catalog.delete("example")

    assert catalog.get("example").status == status
    assert len(catalog.list_loads("example")) == 1


def test_delete_unknown_source_raises_value_error(engine):
    with pytest.raises(ValueError, match="Unknown source ID: missing"):
        make_catalog(engine).delete("missing")
