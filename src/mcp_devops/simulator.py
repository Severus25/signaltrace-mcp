"""
Simulated Kubernetes data provider for MCP DevOps demo.
Uses sample_data/ to provide realistic cluster state without requiring a real cluster.
Supports multiple incident scenarios for comprehensive demos.
"""

import json
from pathlib import Path
from typing import Any


def _find_sample_data_dir() -> Path:
    """Locate sample_data directory relative to this file or cwd."""
    candidates = [
        Path(__file__).parent.parent.parent.parent / "sample_data",
        Path(__file__).parent.parent / "sample_data",
        Path.cwd() / "sample_data",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(
        f"Cannot find sample_data directory. Searched: {[str(c) for c in candidates]}"
    )


SAMPLE_DATA_DIR = _find_sample_data_dir()

AVAILABLE_SCENARIOS = {
    "redis-port-mismatch": "failing_deployment.json",
    "oom-killed": "oom_killed.json",
    "image-pull-backoff": "image_pull_backoff.json",
    "cascading-failure": "cascading_failure.json",
}

_current_scenario_name: str = "redis-port-mismatch"
_scenario_cache: dict[str, dict[str, Any]] = {}


def _load_scenario_file(filename: str) -> dict[str, Any]:
    """Load a scenario from a JSON file."""
    scenario_file = SAMPLE_DATA_DIR / filename
    with open(scenario_file) as f:
        return json.load(f)


def list_scenarios() -> dict[str, str]:
    """List all available incident scenarios with descriptions."""
    result = {}
    for name in AVAILABLE_SCENARIOS:
        data = get_scenario_by_name(name)
        result[name] = data.get("scenario", "No description")
    return result


def set_active_scenario(name: str) -> str:
    """Set the active scenario for all tools."""
    global _current_scenario_name
    if name not in AVAILABLE_SCENARIOS:
        return f"Unknown scenario: {name}. Available: {list(AVAILABLE_SCENARIOS.keys())}"
    _current_scenario_name = name
    return f"Active scenario set to: {name} - {get_scenario()['scenario']}"


def get_scenario_by_name(name: str) -> dict[str, Any]:
    """Get a specific scenario by name (with caching)."""
    if name not in _scenario_cache:
        filename = AVAILABLE_SCENARIOS.get(name, "")
        if not filename:
            raise ValueError(f"Unknown scenario: {name}")
        _scenario_cache[name] = _load_scenario_file(filename)
    return _scenario_cache[name]


def get_scenario() -> dict[str, Any]:
    """Get the currently active scenario data."""
    return get_scenario_by_name(_current_scenario_name)


def get_active_scenario_name() -> str:
    """Get the name of the currently active scenario."""
    return _current_scenario_name


def get_pods(namespace: str | None = None) -> list[dict]:
    """Get pod statuses from simulated cluster."""
    data = get_scenario()
    pods = data["pods"]
    if namespace and namespace != data["namespace"]:
        return []
    return pods


def get_pod_logs(pod_name: str, lines: int = 50) -> list[str]:
    """Get logs for a specific pod."""
    data = get_scenario()
    logs = data.get("logs", {})
    pod_logs = logs.get(pod_name, [f"No logs available for pod '{pod_name}'"])
    return pod_logs[-lines:]


def get_events(namespace: str | None = None) -> list[dict]:
    """Get cluster events."""
    data = get_scenario()
    events = []
    for pod in data["pods"]:
        for event in pod.get("events", []):
            events.append({**event, "pod": pod["name"]})
    return sorted(events, key=lambda e: e.get("timestamp", ""))


def get_deployments(namespace: str | None = None) -> list[dict]:
    """Get recent deployments."""
    data = get_scenario()
    return data.get("recent_deployments", [])


def get_config_diff() -> dict:
    """Get configuration differences between current and previous deployment."""
    data = get_scenario()
    return data.get("config_diff", {})


def get_services(namespace: str | None = None) -> dict:
    """Get service information."""
    data = get_scenario()
    return data.get("services", {})


def get_known_issues() -> list[dict]:
    """Get known issue patterns."""
    data = get_scenario()
    return data.get("known_issues", [])


def get_metrics() -> dict:
    """Get simulated Prometheus-style metrics for the current scenario."""
    data = get_scenario()
    return data.get("metrics", {})


def get_cluster_info() -> dict:
    """Get basic cluster info."""
    data = get_scenario()
    return {
        "cluster": data["cluster"],
        "namespace": data["namespace"],
        "scenario": data["scenario"],
        "timestamp": data["timestamp"],
    }
