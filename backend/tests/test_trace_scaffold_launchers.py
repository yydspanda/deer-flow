"""External Trace configuration must not install or launch an embedded server."""

from __future__ import annotations

import os
import shutil
import subprocess
import tomllib
from pathlib import Path

import pytest
import soc_pingan_host_sidecars as sidecars

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("include_disabled", [False, True])
@pytest.mark.parametrize(
    "environment",
    [{}, {"SOC_TRACE_ENABLED": "true", "TRACE_AGENT_PORT": "invalid"}],
)
def test_trace_client_settings_never_launch_an_embedded_host_service(tmp_path: Path, environment: dict[str, str], include_disabled: bool) -> None:
    specs = sidecars.build_pingan_sidecar_specs(root=tmp_path, environment=environment, include_disabled=include_disabled)

    assert [spec.name for spec in specs] == [
        "model-gateway",
        "legacy-api",
        "legacy-worker",
    ]
    assert specs[0].health_url == "http://127.0.0.1:4001/health"
    assert specs[1].health_url == "http://127.0.0.1:8090/health"
    assert specs[2].readiness_env_var == "SOC_PINGAN_LEGACY_WORKER_READY_FILE"


def test_backend_workspace_and_lock_do_not_install_trace_server() -> None:
    project = tomllib.loads((ROOT / "backend/pyproject.toml").read_text(encoding="utf-8"))
    lock = tomllib.loads((ROOT / "backend/uv.lock").read_text(encoding="utf-8"))

    assert set(project["tool"]["uv"]["workspace"]["members"]) == {
        "packages/harness",
        "packages/extension-api",
    }
    assert "soc-trace-agent" not in project["project"]["dependencies"]
    assert "soc-trace-agent" not in project["tool"]["uv"]["sources"]
    assert set(lock["manifest"]["members"]) == {
        "deer-flow",
        "deerflow-harness",
        "deerflow-extension-api",
    }
    assert "soc-trace-agent" not in {package["name"] for package in lock["package"]}


@pytest.mark.parametrize("target", ["soc-trace-check", "soc-trace-serve", "soc-trace-test"])
@pytest.mark.skipif(shutil.which("make") is None, reason="GNU make is not on PATH")
def test_root_make_no_longer_exposes_embedded_trace_commands(target: str) -> None:
    completed = subprocess.run(
        ["make", "--dry-run", target],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
        env={**os.environ, "LC_ALL": "C"},
    )

    assert completed.returncode != 0
    assert "No rule to make target" in completed.stderr
