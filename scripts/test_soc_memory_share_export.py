"""Offline sharing regressions using only synthetic Memory DTOs and SQLite stores."""

from __future__ import annotations

import codecs
import csv
import hashlib
import json
import math
import os
import sqlite3
import stat
import subprocess
import sys
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts import soc_memory_share_export as share


NOW = datetime(2026, 11, 18, 12, tzinfo=UTC)
CORE = ["process_image:powershell.exe", "command_module:downloadstring"]
RAW_SENTINEL = "RAW_ALERT_NEVER_SHARE"
SECRET_SENTINEL = "ARBITRARY_METADATA_NEVER_SHARE"


def record(memory_id="MEM-GOOD", *, core=None, selected=None):
    components = list(CORE if core is None else core)
    return {
        "schema_version": "soc.memory_record.v1",
        "memory_id": memory_id,
        "version": 2,
        "source_candidate_id": "MC-" + memory_id,
        "memory_type": "detection_lesson",
        "target_artifact": "tenant_memory",
        "status": "confirmed",
        "tenant_scope": "tenant",
        "tenant_id": "synthetic-tenant",
        "summary": "经审核的合成下载命令经验",
        "content": RAW_SENTINEL,
        "reviewed_verdict": "true_positive",
        "business_lesson": {
            "schema_version": "soc.memory_business_lesson.v2",
            "detection_scenario": "命令解释器执行合成下载行为",
            "observed_event": "合成进程通过已绑定命令执行下载动作",
            "conclusion": "符合所列行为与范围时，应保留此合成风险结论。",
            "business_rationale": ["已审核进程与下载命令的绑定关系。"],
            "applicability_conditions": ["进程与命令行为必须同时满足。"],
            "generalization_boundaries": ["不能只凭相同主机或端口推广结论。"],
            "invalidation_conditions": ["出现相反的新证据时必须重新研判。"],
            "handling_guidance": ["核对当前证据与适用范围后供人工参考。"],
        },
        "confidence": 0.95,
        "facets": {
            "source_type": ["edr"],
            "environment": ["dev-corpus-eval"],
            "behavior_component_core": components,
            "behavior_component_strong": components,
            "behavior_component": components,
        },
        "applicability": {
            "profile_id": "pingan.soc",
            "profile_version": "13",
            "feature_schema_version": "pingan.soc.memory_features.v11",
            "policy_version": "soc.memory_applicability_policy.v4",
            "required_facets": {
                "environment": ["dev-corpus-eval"],
                "detection_key": ["synthetic:rule_code:DEMO"],
                "behavior_fingerprint": ["synthetic-frozen-fingerprint"],
            },
            "optional_facets": {},
            "excluded_facets": {},
            "reuse_conditions": [],
            "selected_behavior_components": selected,
            "covered_behavior_components": components,
            "minimum_optional_matches": 0,
            "minimum_strong_anchor_matches": 1,
        },
        "validity": {
            "valid_from": "2026-11-01T00:00:00Z",
            "valid_until": "2027-11-01T00:00:00Z",
            "review_after_days": 180,
            "notes": RAW_SENTINEL,
        },
        "retrieval_enabled": True,
        "retrieval_policy_version": "soc.memory_retrieval_activation_policy.v1",
        "retrieval_valid_until": "2027-05-01T00:00:00Z",
        "retrieval_review_due_at": "2027-04-01T00:00:00Z",
        "retrieval_updated_by": {"actor_id": "synthetic-reviewer"},
        "retrieval_updated_at": "2026-11-02T00:00:00Z",
        "retrieval_reason": "合成审核已允许检索。",
        "created_by": {"actor_id": "synthetic-reviewer"},
        "created_at": "2026-11-01T00:00:00Z",
        "updated_at": "2026-11-02T00:00:00Z",
        "content_hash": "sha256:synthetic-content-hash",
        "facets_hash": "sha256:synthetic-facets-hash",
        "evidence_refs": ["run:SYNTHETIC-RUN"],
        "source": {
            "source_type": "repeated_pattern",
            "run_id": "RUN-" + memory_id,
            "alert_id": "ALERT-" + memory_id,
            "metadata": {
                "experiment_id": "EXP-THREE",
                "learning_generation": "GEN-THREE",
                "api_key": SECRET_SENTINEL,
            },
        },
        "metadata": {
            "experiment_id": "EXP-THREE",
            "learning_generation": "GEN-THREE",
            "confidence_basis": "cohort_consistency_not_probability",
            "support_count_at_creation": 22,
            "distinct_source_count_at_creation": 21,
            "cohort_quality": {
                "support_count": 22,
                "distinct_source_count": 21,
                "conclusive_count": 20,
                "unresolved_count": 2,
                "risk_class_counts": {"risk": 19, "benign": 1, "unresolved": 2},
                "consistency_ratio": 0.95,
                "quality_gate_passed": True,
                "review_kind": "consistent_conclusions",
                "reason_codes": [],
            },
            "api_key": SECRET_SENTINEL,
        },
    }


def candidate(item):
    return {
        "candidate_id": item["source_candidate_id"],
        "status": "confirmed",
        "candidate_type": item["memory_type"],
        "source": deepcopy(item["source"]),
        "metadata": deepcopy(item["metadata"]),
        "reviewed_at": "2026-11-01T00:00:00Z",
        "reviewed_by": {"actor_id": "synthetic-reviewer"},
        "review_reason": "合成审核通过。",
        "content": RAW_SENTINEL,
    }


def snapshot(*items):
    return {
        "schema_version": "soc.memory_share_snapshot.v1",
        "inventory_only": False,
        "scope": {
            "mode": "experiment_generation",
            "experiment_id": "EXP-THREE",
            "learning_generation": "GEN-THREE",
        },
        "records": list(items),
        "candidates": [candidate(item) for item in items],
        "inventory": {},
    }


def make_database(path, *items):
    """Deliberately omits AnalysisRun, raw logs, providers and application schemas."""
    with sqlite3.connect(path) as conn:
        conn.executescript(
            """
            CREATE TABLE soc_memory_records(memory_id TEXT,source_candidate_id TEXT,record_payload TEXT);
            CREATE TABLE soc_memory_candidates(candidate_id TEXT,candidate_payload TEXT);
            CREATE TABLE soc_corpus_rounds(round_id TEXT,experiment_id TEXT,batch TEXT,created_at TEXT,record_payload TEXT);
            CREATE TABLE soc_corpus_round_items(round_id TEXT,job_id TEXT);
            CREATE TABLE soc_processing_jobs(job_id TEXT,run_id TEXT);
            """
        )
        for item in items:
            conn.execute(
                "INSERT INTO soc_memory_records VALUES (?,?,?)",
                (item["memory_id"], item["source_candidate_id"], json.dumps(item)),
            )
            proposed = candidate(item)
            conn.execute(
                "INSERT INTO soc_memory_candidates VALUES (?,?)",
                (proposed["candidate_id"], json.dumps(proposed)),
            )
    return path


def selected_ids(result):
    return [item["memory_id"] for item in result["selected"]]


def overview_by_id(result):
    return {item["memory_id"]: item for item in result["overview"]}


def test_collect_uses_read_only_connection_without_loading_runtime_or_changing_source(
    tmp_path, monkeypatch
):
    database = make_database(tmp_path / "synthetic.db", record())
    before = hashlib.sha256(database.read_bytes()).hexdigest()
    connect = sqlite3.connect
    calls = []

    def readonly_connect(database_uri, *args, **kwargs):
        calls.append((str(database_uri), kwargs))
        assert "mode=ro" in str(database_uri)
        assert kwargs.get("uri") is True
        return connect(database_uri, *args, **kwargs)

    monkeypatch.setattr(share.sqlite3, "connect", readonly_connect)
    collected = share.collect(
        database, experiment_id="EXP-THREE", learning_generation="GEN-THREE"
    )
    assert calls
    assert [item["memory_id"] for item in collected["records"]] == ["MEM-GOOD"]
    assert hashlib.sha256(database.read_bytes()).hexdigest() == before
    serialized = json.dumps(collected, ensure_ascii=False)
    assert RAW_SENTINEL not in serialized
    assert SECRET_SENTINEL not in serialized


def test_explicit_generation_never_mixes_older_missing_or_conflicting_scope(tmp_path):
    good = record()
    old = record("MEM-OLD")
    old["metadata"]["learning_generation"] = "GEN-OLD"
    old["source"]["metadata"]["learning_generation"] = "GEN-OLD"
    missing = record("MEM-MISSING")
    missing["metadata"].pop("learning_generation")
    missing["source"]["metadata"].pop("learning_generation")
    conflicting = record("MEM-CONFLICT")
    conflicting["source"]["metadata"]["learning_generation"] = "GEN-OLD"
    database = make_database(tmp_path / "synthetic.db", good, old, missing, conflicting)
    collected = share.collect(
        database, experiment_id="EXP-THREE", learning_generation="GEN-THREE"
    )
    assert [item["memory_id"] for item in collected["records"]] == ["MEM-GOOD"]
    assert [item["candidate_id"] for item in collected["candidates"]] == [
        good["source_candidate_id"]
    ]


def test_collect_keeps_one_consistent_snapshot_during_an_external_source_update(
    tmp_path, monkeypatch
):
    item = record()
    database = make_database(tmp_path / "synthetic.db", item)
    read = share.Reader.read
    updated = False
    with sqlite3.connect(database) as writer:
        writer.execute("PRAGMA journal_mode=WAL")

        def concurrent_update(reader, sql, params=()):
            nonlocal updated
            if "WHERE memory_id IN" in sql and not updated:
                changed = deepcopy(item)
                changed["confidence"] = 0.1
                changed["business_lesson"]["conclusion"] = (
                    "外部写入后的新结论不能混入旧读取快照。"
                )
                writer.execute(
                    "UPDATE soc_memory_records SET record_payload=? WHERE memory_id=?",
                    (json.dumps(changed), item["memory_id"]),
                )
                writer.commit()
                updated = True
            return read(reader, sql, params)

        monkeypatch.setattr(share.Reader, "read", concurrent_update)
        collected = share.collect(
            database,
            experiment_id="EXP-THREE",
            learning_generation="GEN-THREE",
        )
    assert updated
    assert collected["records"][0]["confidence"] == item["confidence"]
    assert collected["records"][0]["business_lesson"] == item["business_lesson"]


def test_round_scope_uses_source_runs_and_does_not_claim_snapshot_memory_was_learned_there(
    tmp_path,
):
    learned, previous = record("MEM-LEARNED"), record("MEM-SNAPSHOT-ONLY")
    database = make_database(tmp_path / "synthetic.db", learned, previous)
    with sqlite3.connect(database) as conn:
        conn.execute(
            "INSERT INTO soc_corpus_rounds VALUES (?,?,?,?,?)",
            (
                "ROUND-THREE",
                "EXP-THREE",
                "learning",
                "2026-11-01T00:00:00Z",
                json.dumps(
                    {
                        "round_id": "ROUND-THREE",
                        "experiment_id": "EXP-THREE",
                        "learning_generation": "GEN-THREE",
                        "memory_snapshot": [
                            {"memory_id": previous["memory_id"], "version": 2}
                        ],
                        "config_snapshot": {"api_key": SECRET_SENTINEL},
                    }
                ),
            ),
        )
        conn.execute(
            "INSERT INTO soc_corpus_round_items VALUES (?,?)",
            ("ROUND-THREE", "JOB-LEARNED"),
        )
        conn.execute(
            "INSERT INTO soc_processing_jobs VALUES (?,?)",
            ("JOB-LEARNED", learned["source"]["run_id"]),
        )
    collected = share.collect(database, round_id="ROUND-THREE")
    assert [item["memory_id"] for item in collected["records"]] == [
        learned["memory_id"]
    ]
    assert SECRET_SENTINEL not in json.dumps(collected)


def test_default_reading_includes_disabled_memory_but_active_mode_checks_activation():
    active = record("MEM-ACTIVE")
    disabled = record("MEM-DISABLED")
    disabled["retrieval_enabled"] = False
    disabled["retrieval_valid_until"] = None
    disabled["retrieval_review_due_at"] = None
    expired_activation = record("MEM-ACTIVATION-EXPIRED")
    expired_activation["retrieval_valid_until"] = "2026-11-10T00:00:00Z"
    items = snapshot(active, disabled, expired_activation)
    reading = share.curate(items, now=NOW)
    assert set(selected_ids(reading)) == {
        active["memory_id"],
        disabled["memory_id"],
        expired_activation["memory_id"],
    }
    assert selected_ids(share.curate(items, require_active=True, now=NOW)) == [
        active["memory_id"]
    ]
    assert reading["counts"]["selected_records"] == 3


@pytest.mark.parametrize(
    "missing",
    [
        "retrieval_policy_version",
        "retrieval_updated_by",
        "retrieval_updated_at",
        "retrieval_reason",
    ],
)
def test_active_mode_requires_governed_activation_provenance_beyond_enabled_flag(
    missing,
):
    item = record()
    item.pop(missing)
    assert selected_ids(share.curate(snapshot(item), now=NOW)) == [item["memory_id"]]
    assert share.curate(snapshot(item), require_active=True, now=NOW)["selected"] == []


@pytest.mark.parametrize(
    "defect",
    [
        "unreviewed",
        "expired",
        "future",
        "replaced",
        "revision",
        "missing_boundary",
        "negative",
    ],
)
def test_unsuitable_records_cannot_enter_recommended_selection(defect):
    item = record("MEM-" + defect)
    if defect == "unreviewed":
        item["status"] = "pending_review"
    elif defect == "expired":
        item["validity"]["valid_until"] = "2026-11-17T00:00:00Z"
    elif defect == "future":
        item["validity"]["valid_from"] = "2026-12-01T00:00:00Z"
    elif defect == "replaced":
        item["superseded_by_memory_id"] = "MEM-SUCCESSOR"
    elif defect == "revision":
        item["metadata"]["revision_pending"] = True
    elif defect == "missing_boundary":
        item["business_lesson"]["generalization_boundaries"] = []
    elif defect == "negative":
        item["memory_type"] = "negative_memory"
    result = share.curate(snapshot(item), now=NOW)
    assert result["selected"] == []
    assert overview_by_id(result)[item["memory_id"]]["exclusion_reasons"]


def test_core_count_uses_current_selection_intersection_deduplicates_and_excludes_weak_aliases():
    core = [
        *CORE,
        CORE[0],
        "protocol:tcp",
        "network_service:tcp:443",
        "attack_family:command_and_control",
    ]
    item = record(
        "MEM-NARROW",
        core=core,
        selected=[
            CORE[0],
            CORE[0],
            "process_image:not-in-original.exe",
            "protocol:tcp",
        ],
    )
    item["facets"]["behavior_component_weak"] = [
        "http_method:post",
        "network_service:tcp:443",
    ]
    item["facets"]["behavior_component"] += ["process_image:only-optional.exe"]
    result = share.curate(snapshot(item), min_core=1, now=NOW)
    assert selected_ids(result) == [item["memory_id"]]
    scope = result["selected"][0]["core_behavior"]
    assert scope["current_core_count"] == 1
    assert scope["strong_core_count"] == 1
    assert scope["current_components"] == [CORE[0]]
    assert scope["counting_basis"] == "stored_core_not_profile_revalidated"
    assert share.curate(snapshot(item), min_core=2, now=NOW)["selected"] == []


def test_empty_selected_behaviors_do_not_fall_back_to_original_core():
    item = record(selected=[])
    result = share.curate(snapshot(item), min_core=1, now=NOW)
    assert result["selected"] == []


def test_conflicting_source_run_is_excluded_but_missing_candidate_history_is_not_invented():
    item = record()
    conflicting = snapshot(item)
    conflicting["candidates"][0]["source"]["run_id"] = "RUN-ANOTHER-EXPERIMENT"
    result = share.curate(conflicting, now=NOW)
    assert result["selected"] == []
    assert (
        "source_run_conflict"
        in overview_by_id(result)[item["memory_id"]]["exclusion_reasons"]
    )
    missing_history = snapshot(item)
    missing_history["candidates"] = []
    result = share.curate(missing_history, now=NOW)
    assert selected_ids(result) == [item["memory_id"]]


def test_nonfinite_or_boolean_confidence_is_not_promoted_and_missing_basis_is_not_accuracy():
    good = record("MEM-UNVERIFIED-BASIS")
    good["metadata"].pop("confidence_basis")
    items = [good]
    for index, confidence in enumerate([True, math.nan, math.inf]):
        invalid = record("MEM-INVALID-" + str(index))
        invalid["confidence"] = confidence
        items.append(invalid)
    result = share.curate(snapshot(*items), now=NOW)
    assert set(selected_ids(result)) <= {good["memory_id"]}
    for detail in result["selected"]:
        assert detail["quality"].get("confidence_basis") != "calibrated_probability"
    assert "accuracy" not in overview_by_id(result)[good["memory_id"]]


def test_sorting_is_repeatable_and_selection_never_pads_to_limit():
    plain = record("MEM-PLAIN")
    rich = record("MEM-RICH", core=[*CORE, "command_switch:encodedcommand"])
    source = snapshot(plain, rich)
    first = share.curate(source, limit=30, now=NOW)
    second = share.curate(snapshot(rich, plain), limit=30, now=NOW)
    assert selected_ids(first) == selected_ids(second)
    assert selected_ids(first) == ["MEM-RICH", "MEM-PLAIN"]
    assert len(first["selected"]) == 2
    assert share.curate(source, limit=1, now=NOW)["counts"]["selected_records"] == 1


def test_export_preserves_lesson_boundaries_but_not_raw_payloads_and_protects_csv_and_files(
    tmp_path,
):
    item = record('=HYPERLINK("https://example.invalid","synthetic")')
    item["applicability"]["reuse_conditions"] = [
        {
            "facet_key": "role_entity",
            "value_prefix": "source",
            "values": ["source:ip:192.0.2.1"],
        },
        {
            "facet_key": "role_entity",
            "value_prefix": "destination",
            "values": ["destination:ip:192.0.2.2"],
        },
    ]
    database = make_database(tmp_path / "synthetic.db", item)
    collected = share.collect(
        database, experiment_id="EXP-THREE", learning_generation="GEN-THREE"
    )
    result = share.curate(collected, require_active=True, now=NOW)
    assert (
        result["selected"][0]["applicability"]["reuse_conditions"]
        == item["applicability"]["reuse_conditions"]
    )
    destination = tmp_path / "private-export"
    share.write_export(result, destination)
    assert (destination / "selected.csv").read_bytes().startswith(codecs.BOM_UTF8)
    assert (destination / "overview.csv").read_bytes().startswith(codecs.BOM_UTF8)
    with (destination / "selected.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        rows = list(csv.DictReader(handle))
    assert rows
    assert rows[0]["memory_id"].startswith("'=")
    assert (
        rows[0]["feature_schema_version"]
        == item["applicability"]["feature_schema_version"]
    )
    with (destination / "overview.csv").open(
        encoding="utf-8-sig", newline=""
    ) as handle:
        assert (
            list(csv.DictReader(handle))[0]["feature_schema_version"]
            == item["applicability"]["feature_schema_version"]
        )
    assert all(
        not value.lstrip().startswith(("=", "+", "-", "@"))
        for row in rows
        for value in row.values()
        if value
    )
    shared = json.loads((destination / "selected.json").read_text(encoding="utf-8-sig"))
    assert item["business_lesson"]["invalidation_conditions"][0] in json.dumps(
        shared, ensure_ascii=False
    )
    markdown = (destination / "selected.md").read_text(encoding="utf-8")
    current_core_section = markdown.split("### 当前核心行为", 1)[1].split("### ", 1)[0]
    for component in CORE:
        assert component in current_core_section
    for path in destination.iterdir():
        text = path.read_text(encoding="utf-8-sig")
        assert RAW_SENTINEL not in text
        assert SECRET_SENTINEL not in text
        if os.name != "nt":
            assert stat.S_IMODE(path.stat().st_mode) == 0o600
    if os.name != "nt":
        assert stat.S_IMODE(destination.stat().st_mode) == 0o700
    manifest = json.loads((destination / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["purpose"] == "colleague_reading_reference"
    assert manifest["automatic_import"] is False
    assert manifest["accuracy_calibrated"] is False
    for name, digest in manifest["files"].items():
        assert Path(name).name == name
        assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == digest
    original = {path.name: path.read_bytes() for path in destination.iterdir()}
    with pytest.raises((FileExistsError, ValueError, RuntimeError)):
        share.write_export(result, destination)
    assert {path.name: path.read_bytes() for path in destination.iterdir()} == original


def test_inventory_cli_has_no_lesson_content_and_invalid_scope_or_schema_returns_nonzero(
    tmp_path,
):
    item = record()
    database = make_database(tmp_path / "synthetic.db", item)
    script = Path(share.__file__)
    inventory = subprocess.run(
        [sys.executable, "-S", str(script), "--database", str(database), "--inventory"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert inventory.returncode == 0, inventory.stderr
    assert item["business_lesson"]["conclusion"] not in inventory.stdout
    assert item["summary"] not in inventory.stdout
    assert SECRET_SENTINEL not in inventory.stdout + inventory.stderr
    assert RAW_SENTINEL not in inventory.stdout + inventory.stderr
    no_scope = subprocess.run(
        [
            sys.executable,
            "-S",
            str(script),
            "--database",
            str(database),
            "--output-dir",
            str(tmp_path / "missing-scope"),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert no_scope.returncode != 0
    assert not (tmp_path / "missing-scope").exists()
    unsupported = tmp_path / "unsupported.db"
    with sqlite3.connect(unsupported) as conn:
        conn.execute("CREATE TABLE soc_memory_records(memory_id TEXT)")
    before = unsupported.read_bytes()
    invalid_schema = subprocess.run(
        [
            sys.executable,
            "-S",
            str(script),
            "--database",
            str(unsupported),
            "--inventory",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert invalid_schema.returncode != 0
    assert unsupported.read_bytes() == before
