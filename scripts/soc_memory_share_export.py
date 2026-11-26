#!/usr/bin/env python3
"""Export explicitly scoped, reviewed Memory for colleagues to read, using stdlib only.

No application imports, model calls, migrations, or source database writes occur.
Without an explicit scope this command inventories identities and counts only.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

SCHEMA_VERSION = "soc.memory_share_export.v1"
MAX_ROWS = 100_000
PAGE_SIZE = 200
LESSON_FIELDS = (
    "schema_version",
    "detection_scenario",
    "observed_event",
    "conclusion",
    "business_rationale",
    "applicability_conditions",
    "generalization_boundaries",
    "invalidation_conditions",
    "handling_guidance",
)
APPLICABILITY_FIELDS = (
    "schema_version",
    "profile_id",
    "profile_version",
    "feature_schema_version",
    "required_facets",
    "optional_facets",
    "excluded_facets",
    "reuse_conditions",
    "selected_behavior_components",
    "covered_behavior_components",
    "minimum_optional_matches",
    "minimum_strong_anchor_matches",
    "context_only_required_facet_keys",
    "context_only_missing_facet_keys",
    "context_only_similarity_facet_keys",
    "policy_version",
)
QUALITY_FIELDS = (
    "support_count",
    "distinct_source_count",
    "conclusive_count",
    "unresolved_count",
    "consistency_ratio",
    "quality_gate_passed",
    "review_kind",
    "reason_codes",
)
SOURCE_FIELDS = (
    "source_type",
    "source_surface",
    "source_id",
    "run_id",
    "alert_id",
    "queue_id",
)
WEAK_COMPONENT_PREFIXES = (
    "protocol:",
    "network_service:",
    "attack_family:",
    "entity:",
    "role_entity:",
    "source_type:",
    "source_system:",
    "environment:",
    "category:",
    "detection_key:",
    "detection_signature:",
    "ip:",
    "host:",
    "account:",
    "rule:",
)


class ExportError(ValueError):
    """The saved source cannot support this export safely."""


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ExportError("JSON contains duplicate fields")
        result[key] = value
    return result


def _json(value, default=None):
    if value is None:
        return default
    if not isinstance(value, str):
        return value
    return json.loads(value, object_pairs_hook=_pairs)


def _stamp(value):
    if isinstance(value, datetime):
        return (
            value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        )
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (
        parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
    )


def _text(value):
    return value.strip() if isinstance(value, str) and value.strip() else None


def _strings(value):
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        return None
    return sorted({item.strip().casefold() for item in value if item.strip()})


class Reader:
    def __init__(self, connection, query_timeout):
        self.connection = connection
        self.query_timeout = query_timeout

    def read(self, sql, params=()):
        deadline = time.monotonic() + self.query_timeout
        self.connection.set_progress_handler(
            lambda: int(time.monotonic() > deadline), 1000
        )
        rows = []
        try:
            with closing(self.connection.execute(sql, params)) as cursor:
                while page := cursor.fetchmany(PAGE_SIZE):
                    rows.extend(dict(row) for row in page)
                    if len(rows) > MAX_ROWS:
                        raise ExportError(
                            "query row limit exceeded; narrow the explicit scope"
                        )
                    if time.monotonic() > deadline:
                        raise ExportError("read query timed out")
        finally:
            self.connection.set_progress_handler(None, 0)
        return rows


def _identity(row):
    experiments = [
        row.get(key)
        for key in (
            "metadata_experiment_id",
            "source_experiment_id",
            "accumulation_experiment_id",
        )
    ]
    generations = [
        row.get(key)
        for key in (
            "metadata_generation",
            "source_generation",
            "accumulation_generation",
        )
    ]
    if any(
        value is not None and _text(value) is None
        for value in experiments + generations
    ):
        return {
            "status": "conflict",
            "experiment_id": None,
            "learning_generation": None,
        }
    exp = {_text(value) for value in experiments if value is not None}
    gen = {_text(value) for value in generations if value is not None}
    if len(exp) > 1 or len(gen) > 1:
        return {
            "status": "conflict",
            "experiment_id": None,
            "learning_generation": None,
        }
    experiment = next(iter(exp), None)
    generation = next(iter(gen), None)
    # Do not construct a scope by joining two independently incomplete metadata pairs.
    pairs = list(zip(experiments, generations, strict=True))
    complete = any(_text(a) and _text(b) for a, b in pairs)
    return {
        "status": "complete" if complete else "missing",
        "experiment_id": experiment,
        "learning_generation": generation,
    }


def _metadata_rows(reader, table, payload, id_name, columns):
    def scalar(name):
        return name if name in columns else f"json_extract({payload},'$.{name}')"

    return reader.read(f"""SELECT {id_name},
        {scalar("source_candidate_id") if id_name == "memory_id" else "NULL"} AS source_candidate_id,
        {scalar("status")} AS status,
        {scalar("source_run_id") if "source_run_id" in columns else f"json_extract({payload},'$.source.run_id')"} AS source_run_id,
        json_extract({payload},'$.source.source_type') AS source_type,
        json_extract({payload},'$.applicability.profile_id') AS profile_id,
        json_extract({payload},'$.applicability.profile_version') AS profile_version,
        json_extract({payload},'$.metadata.experiment_id') AS metadata_experiment_id,
        json_extract({payload},'$.source.metadata.experiment_id') AS source_experiment_id,
        json_extract({payload},'$.metadata.accumulation_scope.experiment_id') AS accumulation_experiment_id,
        json_extract({payload},'$.metadata.learning_generation') AS metadata_generation,
        json_extract({payload},'$.source.metadata.learning_generation') AS source_generation,
        json_extract({payload},'$.metadata.accumulation_scope.learning_generation') AS accumulation_generation
        FROM {table} ORDER BY {id_name}""")


def _project(reader, table, payload, id_name, ids, *, candidate=False):
    if not ids:
        return []
    scalars = (
        "status",
        "tenant_scope",
        "tenant_id",
        "confidence",
        "created_at",
        "updated_at",
    )
    scalars += (
        ("candidate_type", "reviewed_at", "superseded_by_candidate_id", "superseded_at")
        if candidate
        else (
            "version",
            "memory_type",
            "source_candidate_id",
            "reviewed_verdict",
            "retrieval_enabled",
            "retrieval_valid_until",
            "retrieval_review_due_at",
            "retrieval_updated_at",
            "retrieval_policy_version",
            "deprecated_at",
            "superseded_by_memory_id",
            "superseded_at",
            "content_hash",
            "facets_hash",
        )
    )
    paths = {name: f"$.{name}" for name in scalars}
    nested = {
        "source": SOURCE_FIELDS,
        "validity": ("valid_from", "valid_until", "review_after_days"),
        "applicability": APPLICABILITY_FIELDS,
        "facets": (
            "behavior_component_core",
            "behavior_component_strong",
            "behavior_component_weak",
        ),
        "metadata": (
            "experiment_id",
            "learning_generation",
            "revision_pending",
            "review_needed",
            "source_review_required",
            "source_replacement_review_required",
            "confidence_basis",
            "support_count_at_creation",
            "distinct_source_count_at_creation",
        ),
        "source.metadata": ("experiment_id", "learning_generation", "confidence_basis"),
        "metadata.accumulation_scope": ("experiment_id", "learning_generation"),
        "metadata.cohort_quality": QUALITY_FIELDS,
        "source.metadata.cohort_quality": QUALITY_FIELDS,
    }
    if not candidate:
        nested["business_lesson"] = LESSON_FIELDS
        nested["created_by"] = ("actor_id",)
        nested["retrieval_updated_by"] = ("actor_id",)
    else:
        nested["reviewed_by"] = ("actor_id",)
    for group, names in nested.items():
        for name in names:
            paths[group.replace(".", "__") + "__" + name] = f"$.{group}.{name}"
    fields = ",".join(
        f"json_extract({payload},'{path}') AS [{alias}]"
        for alias, path in paths.items()
    )
    if not candidate:
        fields += f",(json_type({payload},'$.retrieval_reason')='text' AND length(trim(json_extract({payload},'$.retrieval_reason')))>0) AS activation_reason_present"
    result = []
    for start in range(0, len(ids), PAGE_SIZE):
        batch = ids[start : start + PAGE_SIZE]
        rows = reader.read(
            f"SELECT {id_name},{fields} FROM {table} WHERE {id_name} IN ({','.join('?' for _ in batch)}) ORDER BY {id_name}",
            batch,
        )
        for row in rows:
            record = {id_name: row[id_name]}
            for alias in paths:
                value = row[alias]
                if value is None:
                    continue
                # SQLite returns nested arrays/objects as JSON text, scalar strings verbatim.
                if (
                    alias.endswith(
                        (
                            "_facets",
                            "_components",
                            "_conditions",
                            "_keys",
                            "_rationale",
                            "_boundaries",
                            "_guidance",
                            "reason_codes",
                        )
                    )
                    or alias.startswith("facets__")
                    or alias.split("__")[-1]
                    in {
                        "behavior_component_core",
                        "behavior_component_strong",
                        "behavior_component_weak",
                    }
                ):
                    value = _json(value)
                parts = alias.split("__")
                target = record
                for part in parts[:-1]:
                    target = target.setdefault(part, {})
                target[parts[-1]] = value
            if candidate:
                record["reviewed_at"] = record.get("reviewed_at")
            else:
                record["retrieval_enabled"] = record.get("retrieval_enabled") in (
                    True,
                    1,
                )
                record["activation_reason_present"] = row[
                    "activation_reason_present"
                ] in (True, 1)
            for container in (
                record.get("metadata", {}),
                record.get("source", {}).get("metadata", {}),
            ):
                quality = container.get("cohort_quality", {})
                if "quality_gate_passed" in quality:
                    quality["quality_gate_passed"] = quality["quality_gate_passed"] in (
                        True,
                        1,
                    )
            result.append(record)
    return result


def collect(
    database: Path,
    *,
    experiment_id=None,
    learning_generation=None,
    round_id=None,
    all_scopes=False,
    query_timeout=30,
):
    """Read one consistent SQLite snapshot, or inventory only when scope is omitted."""
    if not 0 < query_timeout <= 60:
        raise ExportError("query-timeout must be greater than 0 and at most 60 seconds")
    if bool(experiment_id) != bool(learning_generation):
        raise ExportError("specify both --experiment and --learning-generation")
    if sum((bool(experiment_id), bool(round_id), bool(all_scopes))) > 1:
        raise ExportError("choose one explicit scope")
    database = Path(database).expanduser().resolve()
    if not database.is_file():
        raise ExportError("database does not exist; no database will be created")
    inventory_only = not (experiment_id or round_id or all_scopes)
    with closing(
        sqlite3.connect(
            database.as_uri() + "?mode=ro", uri=True, isolation_level=None, timeout=2
        )
    ) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA query_only=ON").close()
        connection.execute("BEGIN").close()
        reader = Reader(connection, query_timeout)
        tables = {
            row["name"]
            for row in reader.read("SELECT name FROM sqlite_master WHERE type='table'")
        }
        required = {"soc_memory_records", "soc_memory_candidates"}
        if required - tables:
            raise ExportError(
                "database is missing Memory tables; no migrations will run"
            )
        columns = {
            table: {row["name"] for row in reader.read(f"PRAGMA table_info({table})")}
            for table in required
        }
        records = _metadata_rows(
            reader,
            "soc_memory_records",
            "record_payload",
            "memory_id",
            columns["soc_memory_records"],
        )
        candidates = _metadata_rows(
            reader,
            "soc_memory_candidates",
            "candidate_payload",
            "candidate_id",
            columns["soc_memory_candidates"],
        )
        for row in records + candidates:
            row["scope_identity"] = _identity(row)
        rounds = []
        if "soc_corpus_rounds" in tables:
            rounds = reader.read("""SELECT round_id,experiment_id,batch,created_at,
                json_extract(record_payload,'$.learning_generation') AS learning_generation,
                json_extract(record_payload,'$.state') AS state
                FROM soc_corpus_rounds WHERE batch='learning' ORDER BY created_at,round_id""")
        groups = defaultdict(lambda: {"records": Counter(), "candidates": Counter()})
        for name, rows in (("records", records), ("candidates", candidates)):
            for row in rows:
                identity = row["scope_identity"]
                key = (
                    identity["experiment_id"],
                    identity["learning_generation"],
                    identity["status"],
                )
                groups[key][name][row["status"] or "unknown"] += 1
        inventories = [
            {
                "experiment_id": key[0],
                "learning_generation": key[1],
                "identity_status": key[2],
                "record_status_counts": dict(value["records"]),
                "candidate_status_counts": dict(value["candidates"]),
            }
            for key, value in sorted(
                groups.items(), key=lambda pair: tuple(str(x) for x in pair[0])
            )
        ]
        latest = {}
        for row in rounds:
            latest[row["experiment_id"]] = row["learning_generation"]
        inventory = {
            "total_records": len(records),
            "total_candidates": len(candidates),
            "record_status_counts": dict(
                Counter(row["status"] or "unknown" for row in records)
            ),
            "candidate_status_counts": dict(
                Counter(row["status"] or "unknown" for row in candidates)
            ),
            "scopes": inventories,
            "learning_rounds": rounds,
            "latest_saved_learning_generation_by_experiment": latest,
            "limits": [
                "Current states and saved generations only; no round ordinal is inferred.",
                "Candidates are not reviewed Memory records.",
            ],
        }
        scope = {"mode": "inventory"}
        source_runs = None
        if experiment_id:
            scope = {
                "mode": "experiment_generation",
                "experiment_id": experiment_id,
                "learning_generation": learning_generation,
            }
            if not any(
                r["experiment_id"] == experiment_id
                and r["learning_generation"] == learning_generation
                for r in rounds
            ) and not any(
                r["scope_identity"]["status"] == "complete"
                and r["scope_identity"]["experiment_id"] == experiment_id
                and r["scope_identity"]["learning_generation"] == learning_generation
                for r in records + candidates
            ):
                raise ExportError(
                    "explicit experiment/generation was not found; no fallback scope is used"
                )
        elif round_id:
            matches = [row for row in rounds if row["round_id"] == round_id]
            if len(matches) != 1:
                raise ExportError(
                    "explicit learning round was not found; validation rounds are not a learning source scope"
                )
            round_ = matches[0]
            needed = {"soc_corpus_round_items", "soc_processing_jobs"}
            if needed - tables:
                raise ExportError("round source-run index is unavailable")
            source_runs = {
                row["run_id"]
                for row in reader.read(
                    """SELECT DISTINCT j.run_id FROM soc_corpus_round_items i
                JOIN soc_processing_jobs j ON j.job_id=i.job_id WHERE i.round_id=? AND j.run_id IS NOT NULL""",
                    (round_id,),
                )
            }
            scope = {
                "mode": "round_source_runs",
                "round_id": round_id,
                "experiment_id": round_["experiment_id"],
                "learning_generation": round_["learning_generation"],
                "source_run_count": len(source_runs),
                "limits": "Source-run membership only, not all lessons accumulated later in the same generation.",
            }
        elif all_scopes:
            scope = {"mode": "all_scopes", "explicit_all_scopes": True}

        def in_scope(row):
            identity = row["scope_identity"]
            if inventory_only:
                return False
            if all_scopes:
                return True
            if identity["status"] == "conflict":
                return False
            if source_runs is not None:
                if row["source_run_id"] not in source_runs:
                    return False
                if identity["experiment_id"] not in (None, scope["experiment_id"]):
                    return False
                if scope["learning_generation"] is not None:
                    return (
                        identity["status"] == "complete"
                        and identity["learning_generation"]
                        == scope["learning_generation"]
                    )
                return identity["learning_generation"] is None
            return (
                identity["status"] == "complete"
                and identity["experiment_id"] == experiment_id
                and identity["learning_generation"] == learning_generation
            )

        selected_records = [row for row in records if in_scope(row)]
        selected_candidates = [row for row in candidates if in_scope(row)]
        candidate_meta = {row["candidate_id"]: row for row in candidates}
        related_ids = {
            row["source_candidate_id"]
            for row in selected_records
            if row["source_candidate_id"]
        }
        candidate_ids = sorted(
            related_ids | {row["candidate_id"] for row in selected_candidates}
        )
        projected_candidates = _project(
            reader,
            "soc_memory_candidates",
            "candidate_payload",
            "candidate_id",
            candidate_ids,
            candidate=True,
        )
        candidate_projection = {
            row["candidate_id"]: row for row in projected_candidates
        }
        projected = _project(
            reader,
            "soc_memory_records",
            "record_payload",
            "memory_id",
            [row["memory_id"] for row in selected_records],
        )
        record_meta = {row["memory_id"]: row for row in selected_records}
        for record in projected:
            meta = record_meta[record["memory_id"]]
            record["scope_identity"] = meta["scope_identity"]
            record["source_candidate_id"] = meta["source_candidate_id"]
            candidate = candidate_projection.get(record["source_candidate_id"])
            record["candidate_review"] = candidate
            record["scope_issues"] = []
            if meta["scope_identity"]["status"] != "complete" and source_runs is None:
                record["scope_issues"].append(
                    "scope_identity_" + meta["scope_identity"]["status"]
                )
            linked = candidate_meta.get(record["source_candidate_id"])
            if linked:
                if linked["scope_identity"]["status"] == "conflict":
                    record["scope_issues"].append("candidate_scope_conflict")
                elif (
                    linked["scope_identity"]["status"] == "complete"
                    and linked["scope_identity"] != meta["scope_identity"]
                ):
                    record["scope_issues"].append("candidate_scope_mismatch")
                if (
                    linked["source_run_id"]
                    and meta["source_run_id"]
                    and linked["source_run_id"] != meta["source_run_id"]
                ):
                    record["scope_issues"].append("source_run_conflict")
        connection.execute("ROLLBACK").close()
    return {
        "schema_version": SCHEMA_VERSION,
        "inventory_only": inventory_only,
        "scope": scope,
        "inventory": inventory,
        "records": projected,
        "candidates": [
            candidate_projection[row["candidate_id"]]
            for row in selected_candidates
            if row["candidate_id"] in candidate_projection
        ],
    }


def _core(record):
    facets = record.get("facets") or {}
    spec = record.get("applicability") or {}
    required = spec.get("required_facets") or {}
    original = _strings(facets.get("behavior_component_core"))
    if original is None:
        original = _strings(required.get("behavior_component_core"))
    selected_raw = spec.get("selected_behavior_components")
    selected = _strings(selected_raw) if selected_raw is not None else None
    strong = set(_strings(facets.get("behavior_component_strong")) or [])
    weak = set(_strings(facets.get("behavior_component_weak")) or [])
    current = (
        None
        if original is None or (selected_raw is not None and not selected)
        else sorted(
            set(original) & set(selected) if selected is not None else set(original)
        )
    )
    if current is not None:
        current = [
            value
            for value in current
            if not value.startswith(WEAK_COMPONENT_PREFIXES)
            and (value not in weak or value in strong)
        ]
    return {
        "original_components": original,
        "selected_components": selected,
        "current_components": current,
        "required_behavior_count": len(selected)
        if selected is not None
        else (len(original) if original is not None else None),
        "current_core_count": len(current) if current is not None else None,
        "strong_core_count": len(set(current) & strong)
        if current is not None
        else None,
        "counting_basis": "stored_core_not_profile_revalidated",
    }


def _quality(record):
    metadata = record.get("metadata") or {}
    source_metadata = (record.get("source") or {}).get("metadata") or {}
    candidate = record.get("candidate_review") or {}
    candidate_meta = candidate.get("metadata") or {}
    quality = (
        metadata.get("cohort_quality")
        or source_metadata.get("cohort_quality")
        or candidate_meta.get("cohort_quality")
        or {}
    )

    def count(name, fallback=None):
        value = quality.get(
            name,
            metadata.get(fallback, candidate_meta.get(fallback)) if fallback else None,
        )
        return (
            value
            if isinstance(value, int) and not isinstance(value, bool) and value >= 0
            else None
        )

    return {
        "creation_support_count": count("support_count", "support_count_at_creation"),
        "creation_distinct_source_count": count(
            "distinct_source_count", "distinct_source_count_at_creation"
        ),
        "creation_conclusive_count": count("conclusive_count"),
        "creation_unresolved_count": count("unresolved_count"),
        "creation_consistency_ratio": quality.get("consistency_ratio"),
        "quality_gate_passed": quality.get("quality_gate_passed"),
        "review_kind": quality.get("review_kind"),
        "confidence_basis": metadata.get("confidence_basis")
        or source_metadata.get("confidence_basis")
        or candidate_meta.get("confidence_basis")
        or "unknown",
        "statistics_basis": "frozen_at_candidate_creation_not_current_support",
    }


def _lesson(record):
    lesson = record.get("business_lesson")
    if not isinstance(lesson, dict):
        return None
    cleaned = {key: lesson[key] for key in LESSON_FIELDS if key in lesson}
    text_fields = ("detection_scenario", "observed_event", "conclusion")
    list_fields = (
        "business_rationale",
        "applicability_conditions",
        "generalization_boundaries",
        "invalidation_conditions",
        "handling_guidance",
    )
    if any(not _text(cleaned.get(key)) for key in text_fields):
        return None
    if any(
        not isinstance(cleaned.get(key), list)
        or not cleaned[key]
        or any(not _text(value) for value in cleaned[key])
        for key in list_fields
    ):
        return None
    return cleaned


def _safe_spec(spec):
    if not isinstance(spec, dict):
        return None
    result = {key: spec[key] for key in APPLICABILITY_FIELDS if key in spec}
    if isinstance(result.get("reuse_conditions"), list):
        result["reuse_conditions"] = [
            {
                key: item[key]
                for key in ("facet_key", "value_prefix", "values")
                if key in item
            }
            for item in result["reuse_conditions"]
            if isinstance(item, dict)
        ]
    return result


def curate(
    snapshot,
    *,
    min_confidence=0.9,
    min_core=2,
    limit=30,
    now=None,
    require_active=False,
):
    """Apply reproducible reading filters to saved fields; this is not Runtime eligibility."""
    if (
        not isinstance(min_confidence, (int, float))
        or not math.isfinite(min_confidence)
        or not 0 <= min_confidence <= 1
    ):
        raise ExportError("min-confidence must be between 0 and 1")
    if isinstance(min_core, bool) or not isinstance(min_core, int) or min_core < 1:
        raise ExportError("min-core must be a positive integer")
    if (
        isinstance(limit, bool)
        or not isinstance(limit, int)
        or not 1 <= limit <= MAX_ROWS
    ):
        raise ExportError("limit must be between 1 and the row cap")
    now = _stamp(now or datetime.now(UTC))
    if now is None:
        raise ExportError("invalid evaluation timestamp")
    overview, eligible = [], []
    candidate_index = {
        item["candidate_id"]: item for item in snapshot.get("candidates", [])
    }
    for stored_record in snapshot.get("records", []):
        record = dict(stored_record)
        record["candidate_review"] = (
            record.get("candidate_review")
            or candidate_index.get(record.get("source_candidate_id"))
            or {}
        )
        reasons = list(record.get("scope_issues") or [])
        core, quality = _core(record), _quality(record)
        lesson = _lesson(record)
        candidate = record.get("candidate_review") or {}
        record_run = (record.get("source") or {}).get("run_id")
        candidate_run = (candidate.get("source") or {}).get("run_id")
        if record_run and candidate_run and record_run != candidate_run:
            reasons.append("source_run_conflict")
        status = record.get("status")
        if status != "confirmed":
            reasons.append("record_not_confirmed")
        if record.get("memory_type") not in {"detection_lesson", "benign_pattern"}:
            reasons.append("memory_type_not_selected_for_reading")
        if record.get("superseded_by_memory_id") or record.get("superseded_at"):
            reasons.append("record_superseded")
        if record.get("deprecated_at"):
            reasons.append("record_deprecated")
        metadata = record.get("metadata") or {}
        review_flags = (
            "revision_pending",
            "review_needed",
            "source_review_required",
            "source_replacement_review_required",
        )
        if any(metadata.get(key) for key in review_flags) or any(
            (candidate.get("metadata") or {}).get(key) for key in review_flags
        ):
            reasons.append("record_requires_review")
        if candidate.get("status") in {
            "rejected",
            "superseded",
            "deprecated",
            "expired",
        }:
            reasons.append("source_candidate_closed")
        if lesson is None:
            reasons.append("business_lesson_incomplete")
        if not record.get("applicability"):
            reasons.append("applicability_unknown")
        validity = record.get("validity") or {}
        start, end = (
            _stamp(validity.get("valid_from")),
            _stamp(validity.get("valid_until")),
        )
        if start is None or (validity.get("valid_until") is not None and end is None):
            reasons.append("record_validity_unknown")
        elif start > now:
            reasons.append("record_not_yet_valid")
        elif end is not None and (end <= now or end <= start):
            reasons.append("record_expired")
        confidence = record.get("confidence")
        if (
            isinstance(confidence, bool)
            or not isinstance(confidence, (int, float))
            or not math.isfinite(confidence)
            or not 0 <= confidence <= 1
        ):
            reasons.append("confidence_unknown")
            confidence = None
        elif confidence < min_confidence:
            reasons.append("confidence_below_threshold")
        if core["current_core_count"] is None:
            reasons.append("core_behavior_unknown")
        elif core["current_core_count"] < min_core:
            reasons.append("core_behavior_below_threshold")
        active_reasons = []
        if record.get("retrieval_enabled") is not True:
            active_reasons.append("retrieval_disabled")
        if (
            record.get("retrieval_policy_version")
            != "soc.memory_retrieval_activation_policy.v1"
        ):
            active_reasons.append("activation_policy_unknown")
        if not _text((record.get("retrieval_updated_by") or {}).get("actor_id")):
            active_reasons.append("activation_actor_unknown")
        if _stamp(record.get("retrieval_updated_at")) is None:
            active_reasons.append("activation_time_unknown")
        if not record.get(
            "activation_reason_present", bool(_text(record.get("retrieval_reason")))
        ):
            active_reasons.append("activation_reason_unknown")
        for key, code in (
            ("retrieval_valid_until", "retrieval_validity"),
            ("retrieval_review_due_at", "retrieval_review"),
        ):
            stamp = _stamp(record.get(key))
            if stamp is None:
                active_reasons.append(code + "_unknown")
            elif stamp <= now:
                active_reasons.append(code + "_expired")
        if require_active:
            reasons.extend(active_reasons)
        reasons = list(dict.fromkeys(reasons))
        source = {
            key: (record.get("source") or {}).get(key)
            for key in SOURCE_FIELDS
            if (record.get("source") or {}).get(key) is not None
        }
        spec = _safe_spec(record.get("applicability"))
        review = {
            "record_status": status,
            "candidate_status": candidate.get("status"),
            "reviewed_at": candidate.get("reviewed_at"),
            "reviewer_id": (candidate.get("reviewed_by") or {}).get("actor_id"),
            "created_by": (record.get("created_by") or {}).get("actor_id"),
            "review_history_available": bool(candidate),
            "retrieval_enabled": record.get("retrieval_enabled") is True,
            "activation_policy_version": record.get("retrieval_policy_version"),
            "active_reading_gate_issues": active_reasons,
        }
        item = {
            key: record.get(key)
            for key in (
                "memory_id",
                "version",
                "memory_type",
                "source_candidate_id",
                "tenant_id",
                "tenant_scope",
                "reviewed_verdict",
                "content_hash",
                "facets_hash",
                "created_at",
                "updated_at",
            )
        }
        item.update(
            {
                "business_lesson": lesson,
                "applicability": spec,
                "core_behavior": core,
                "quality": quality,
                "review": review,
                "source": source,
                "scope_identity": record.get("scope_identity"),
                "confidence": confidence,
                "validity": {
                    key: validity.get(key)
                    for key in ("valid_from", "valid_until", "review_after_days")
                },
                "retrieval_valid_until": record.get("retrieval_valid_until"),
                "retrieval_review_due_at": record.get("retrieval_review_due_at"),
            }
        )
        row = {
            "memory_id": record.get("memory_id"),
            "source_candidate_id": record.get("source_candidate_id"),
            "memory_type": record.get("memory_type"),
            "status": status,
            "candidate_status": candidate.get("status"),
            "source_type": source.get("source_type"),
            "profile_id": (spec or {}).get("profile_id"),
            "profile_version": (spec or {}).get("profile_version"),
            "feature_schema_version": (spec or {}).get("feature_schema_version"),
            "confidence": confidence,
            "confidence_basis": quality["confidence_basis"],
            "required_behavior_count": core["required_behavior_count"],
            "current_core_count": core["current_core_count"],
            "strong_core_count": core["strong_core_count"],
            "creation_support_count": quality["creation_support_count"],
            "creation_distinct_source_count": quality["creation_distinct_source_count"],
            "creation_conclusive_count": quality["creation_conclusive_count"],
            "retrieval_enabled": review["retrieval_enabled"],
            "eligible": not reasons,
            "selected": False,
            "exclusion_reasons": reasons,
            "active_reading_gate_issues": active_reasons,
        }
        overview.append(row)
        if not reasons:
            eligible.append((item, row))

    def sort_key(pair):
        item = pair[0]
        quality = item["quality"]

        # Unknown support sorts last, but remains null in every exported field.
        def support(key):
            return quality[key] if quality[key] is not None else -1

        return (
            -item["core_behavior"]["current_core_count"],
            -support("creation_distinct_source_count"),
            -support("creation_conclusive_count"),
            -item["confidence"],
            str(item["memory_id"]),
        )

    eligible.sort(key=sort_key)
    for _, row in eligible[:limit]:
        row["selected"] = True
    for _, row in eligible[limit:]:
        row["exclusion_reasons"] = ["selection_limit"]
    return {
        "schema_version": SCHEMA_VERSION,
        "scope": snapshot.get("scope", {}),
        "evaluated_at": now.isoformat(),
        "rules": {
            "min_confidence": min_confidence,
            "min_core": min_core,
            "limit": limit,
            "require_active": require_active,
            "memory_types": ["detection_lesson", "benign_pattern"],
            "core_counting_basis": "stored_core_not_profile_revalidated",
            "weak_component_prefixes_excluded": list(WEAK_COMPONENT_PREFIXES),
            "ranking": [
                "current_core_count_desc",
                "creation_distinct_source_count_desc",
                "creation_conclusive_count_desc",
                "confidence_desc",
                "memory_id_asc",
            ],
            "confidence_interpretation": "Uncalibrated saved score; repeated-pattern scores are creation-time cohort consistency, not accuracy.",
            "support_interpretation": "Creation-time statistics only; missing measurements stay null.",
        },
        "purpose": "colleague_reading_reference",
        "accuracy_calibrated": False,
        "automatic_import": False,
        "counts": {
            "total_records": len(overview),
            "total_candidates": len(snapshot.get("candidates", [])),
            "eligible_records": len(eligible),
            "selected_records": min(limit, len(eligible)),
        },
        "overview": sorted(overview, key=lambda row: str(row["memory_id"])),
        "selected": [item for item, _ in eligible[:limit]],
    }


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    value = str(value)
    return (
        "'" + value
        if value.lstrip().startswith(("=", "+", "-", "@"))
        or value.startswith(("\t", "\r", "\n"))
        else value
    )


def _csv(rows, fallback):
    stream = io.StringIO(newline="")
    fields = sorted({key for row in rows for key in row}) if rows else fallback
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    writer.writerows({key: _cell(row.get(key)) for key in fields} for row in rows)
    return stream.getvalue().encode("utf-8-sig")


def _markdown(result):
    lines = [
        "# 已审核经验阅读参考",
        "",
        "仅供同事阅读；未自动导入，未授予处置或复用权限。置信度是未校准的保存数值，不代表准确率。",
        "",
        "核心计数来自已保存、当前必选的条件，未重新验证 Profile 指纹；数量不能证明语义质量。支持统计冻结于候选创建时。",
        "",
        "全局排序只用于安排阅读顺序；不同来源和 Profile 的原子数量不能直接比较语义质量，须在相同 Profile 内复核。",
        "",
        "范围：" + json.dumps(result["scope"], ensure_ascii=False),
        "",
        f"范围内 {result['counts']['total_records']} 条记录，符合筛选 {result['counts']['eligible_records']} 条，入选 {result['counts']['selected_records']} 条；不足不补齐。",
        "",
    ]
    labels = {
        "detection_scenario": "检测场景",
        "observed_event": "业务事件",
        "conclusion": "审核结论",
        "business_rationale": "业务依据",
        "applicability_conditions": "适用条件",
        "generalization_boundaries": "泛化边界",
        "invalidation_conditions": "失效条件",
        "handling_guidance": "处理建议",
    }
    for item in result["selected"]:
        lines.extend(
            [
                "## " + str(item["memory_id"]),
                "",
                f"类型：{item['memory_type']}；Memory 来源：{item['source'].get('source_type', 'unknown')}；Profile：{item['applicability'].get('profile_id', 'unknown')} / {item['applicability'].get('profile_version', 'unknown')} / {item['applicability'].get('feature_schema_version', 'unknown')}",
                "",
                f"保存置信度：{item['confidence']}（{item['quality']['confidence_basis']}）；当前核心：{item['core_behavior']['current_core_count']}；其中 strong 核心：{item['core_behavior']['strong_core_count']}；检索启用：{item['review']['retrieval_enabled']}",
                "",
            ]
        )
        lines.extend(["### 当前核心行为", ""])
        lines.extend(
            "- " + value for value in item["core_behavior"]["current_components"]
        )
        lines.append("")
        for key, label in labels.items():
            value = item["business_lesson"][key]
            lines.extend(["### " + label, ""])
            lines.extend(
                ["- " + str(x) for x in value]
                if isinstance(value, list)
                else [str(value)]
            )
            lines.append("")
        lines.extend(
            [
                "### 保存的机器适用范围",
                "",
                "```json",
                json.dumps(item["applicability"], ensure_ascii=False, indent=2),
                "```",
                "",
                "来源ID：" + json.dumps(item["source"], ensure_ascii=False),
                "",
                "创建时支持统计：" + json.dumps(item["quality"], ensure_ascii=False),
                "",
                "有效期：" + json.dumps(item["validity"], ensure_ascii=False),
                "",
            ]
        )
    return ("\n".join(lines) + "\n").encode("utf-8")


def write_export(result, output_dir):
    """Publish a private new artifact directory only after every file is complete."""
    output = Path(output_dir).expanduser()
    if output.exists() or output.is_symlink():
        raise ExportError(
            "output directory already exists; history will not be overwritten"
        )
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=".memory-share-", dir=output.parent
    ) as temporary:
        staging = Path(temporary)
        staging.chmod(0o700)
        selected_rows = []
        for item in result["selected"]:
            row = {
                key: item[key]
                for key in (
                    "memory_id",
                    "version",
                    "memory_type",
                    "confidence",
                    "source_candidate_id",
                )
            }
            row.update(
                {
                    "source": item["source"],
                    "business_lesson": item["business_lesson"],
                    "applicability": item["applicability"],
                    "feature_schema_version": item["applicability"].get(
                        "feature_schema_version"
                    ),
                    "current_core_count": item["core_behavior"]["current_core_count"],
                    "strong_core_count": item["core_behavior"]["strong_core_count"],
                    "quality": item["quality"],
                    "review": item["review"],
                    "validity": item["validity"],
                }
            )
            selected_rows.append(row)
        public = {
            key: result[key]
            for key in (
                "schema_version",
                "scope",
                "evaluated_at",
                "rules",
                "purpose",
                "accuracy_calibrated",
                "automatic_import",
                "counts",
                "selected",
            )
        }
        files = {
            "overview.csv": _csv(
                result["overview"],
                ["memory_id", "eligible", "selected", "exclusion_reasons"],
            ),
            "selected.csv": _csv(selected_rows, ["memory_id", "business_lesson"]),
            "selected.json": (
                json.dumps(public, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
            ).encode("utf-8"),
            "selected.md": _markdown(result),
        }
        manifest = {
            key: result[key]
            for key in (
                "schema_version",
                "scope",
                "evaluated_at",
                "rules",
                "purpose",
                "accuracy_calibrated",
                "automatic_import",
                "counts",
            )
        }
        manifest.update(
            {
                "read_only": True,
                "model_calls": 0,
                "files": {
                    name: hashlib.sha256(data).hexdigest()
                    for name, data in files.items()
                },
                "tool_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            }
        )
        for name, data in files.items():
            path = staging / name
            path.write_bytes(data)
            path.chmod(0o600)
        path = staging / "manifest.json"
        path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        path.chmod(0o600)
        # mkdir provides an atomic no-overwrite reservation; publish the manifest last.
        output.mkdir(mode=0o700)
        try:
            for name in (*files, "manifest.json"):
                os.replace(staging / name, output / name)
        except BaseException:
            shutil.rmtree(output)
            raise
    return output


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="只读盘点或导出已审核经验供阅读；不调用模型、不迁移、不修改数据库"
    )
    parser.add_argument("--root", type=Path, default=Path.home() / "deer-flow")
    parser.add_argument("--database", type=Path)
    parser.add_argument(
        "--inventory",
        action="store_true",
        help="只列范围身份和数量；不导出经验正文（无范围时默认）",
    )
    parser.add_argument("--experiment", dest="experiment_id")
    parser.add_argument("--learning-generation")
    parser.add_argument(
        "--round", dest="round_id", help="明确的 learning round；只选直接来源 run"
    )
    parser.add_argument(
        "--all-scopes", action="store_true", help="明确导出全部范围，并在清单中标注"
    )
    parser.add_argument("--min-confidence", type=float, default=0.9)
    parser.add_argument("--min-core", type=int, default=2)
    parser.add_argument("--limit", type=int, default=30)
    parser.add_argument(
        "--require-active",
        action="store_true",
        help="额外要求检索已启用及复审、检索有效期均未到期",
    )
    parser.add_argument("--query-timeout", type=float, default=30)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.inventory and any(
            (
                args.experiment_id,
                args.learning_generation,
                args.round_id,
                args.all_scopes,
            )
        ):
            raise ExportError("--inventory cannot be combined with an export scope")
        if args.output_dir and not any(
            (args.experiment_id, args.round_id, args.all_scopes)
        ):
            raise ExportError("--output-dir requires an explicit export scope")
        root = args.root.expanduser().resolve()
        snapshot = collect(
            args.database or root / "backend/.deer-flow/data/soc_agent_dev.db",
            experiment_id=args.experiment_id,
            learning_generation=args.learning_generation,
            round_id=args.round_id,
            all_scopes=args.all_scopes,
            query_timeout=args.query_timeout,
        )
        if snapshot["inventory_only"]:
            print(
                json.dumps(
                    {
                        "schema_version": SCHEMA_VERSION,
                        "inventory_only": True,
                        "inventory": snapshot["inventory"],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        result = curate(
            snapshot,
            min_confidence=args.min_confidence,
            min_core=args.min_core,
            limit=args.limit,
            require_active=args.require_active,
        )
        output = args.output_dir or root / "backend/.deer-flow/soc-validation" / (
            "memory-share-"
            + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            + "-"
            + uuid4().hex[:8]
        )
        path = write_export(result, output)
        print(
            json.dumps(
                {
                    "status": "exported",
                    "output_dir": str(path),
                    "scope": result["scope"],
                    "counts": result["counts"],
                    "read_only": True,
                    "model_calls": 0,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    except (ExportError, OSError, sqlite3.Error, json.JSONDecodeError) as exc:
        # Never echo SQLite payloads or experience prose in terminal diagnostics.
        message = str(exc) if isinstance(exc, ExportError) else type(exc).__name__
        print("error: " + message, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
