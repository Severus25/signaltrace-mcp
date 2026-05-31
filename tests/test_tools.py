"""Tests for MCP DevOps tools."""

import json
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from mcp_devops.simulator import (
    get_pods,
    get_pod_logs,
    get_deployments,
    get_config_diff,
    get_services,
    get_known_issues,
    get_cluster_info,
)
from mcp_devops.analysis.engine import analyze_root_cause, assess_blast_radius
from mcp_devops.analysis.timeline import build_timeline, summarize_timeline


def test_simulator_loads_data():
    """Test that simulator loads sample data correctly."""
    info = get_cluster_info()
    assert info["cluster"] == "prod-us-east-1"
    assert info["namespace"] == "payments"
    print("✅ test_simulator_loads_data passed")


def test_get_pods():
    """Test pod retrieval."""
    pods = get_pods("payments")
    assert len(pods) == 3
    failing = [p for p in pods if p["status"] == "CrashLoopBackOff"]
    assert len(failing) == 2
    print("✅ test_get_pods passed")


def test_get_pod_logs():
    """Test log retrieval."""
    logs = get_pod_logs("payments-api-7f8b9c4d6-xk2m1")
    assert len(logs) > 0
    assert any("FATAL" in line for line in logs)
    assert any("Redis" in line for line in logs)
    print("✅ test_get_pod_logs passed")


def test_config_diff():
    """Test config diff retrieval."""
    diff = get_config_diff()
    assert diff["configmap"] == "payments-api-config"
    assert diff["previous"]["REDIS_PORT"] == "6379"
    assert diff["current"]["REDIS_PORT"] == "6380"
    print("✅ test_config_diff passed")


def test_root_cause_analysis():
    """Test that root cause analysis correctly identifies port mismatch."""
    pods = get_pods("payments")
    logs = {"payments-api-7f8b9c4d6-xk2m1": get_pod_logs("payments-api-7f8b9c4d6-xk2m1")}
    config_diff = get_config_diff()
    deployments = get_deployments()
    services = get_services()
    known_issues = get_known_issues()

    hypotheses = analyze_root_cause(pods, logs, config_diff, deployments, services, known_issues)

    assert len(hypotheses) > 0
    top = hypotheses[0]
    assert top.confidence >= 0.90
    assert "port" in top.title.lower() or "mismatch" in top.title.lower()
    assert top.safe_to_auto_remediate is True
    print(f"✅ test_root_cause_analysis passed (top hypothesis: {top.title}, confidence: {top.confidence:.0%})")


def test_blast_radius():
    """Test blast radius assessment."""
    pods = get_pods("payments")
    services = get_services()
    blast = assess_blast_radius(pods, services)

    assert blast["affected_pods"] == 2
    assert blast["total_pods"] == 3
    assert blast["severity"] in ["critical", "high"]
    print(f"✅ test_blast_radius passed (severity: {blast['severity']})")


def test_timeline():
    """Test incident timeline reconstruction."""
    pods = get_pods("payments")
    logs = {"payments-api-7f8b9c4d6-xk2m1": get_pod_logs("payments-api-7f8b9c4d6-xk2m1")}
    deployments = get_deployments()

    timeline = build_timeline(pods, logs, deployments)
    assert len(timeline) > 0

    summary = summarize_timeline(timeline)
    assert "Timeline" in summary
    assert "🔴" in summary  # Should have error entries
    print(f"✅ test_timeline passed ({len(timeline)} events)")


if __name__ == "__main__":
    test_simulator_loads_data()
    test_get_pods()
    test_get_pod_logs()
    test_config_diff()
    test_root_cause_analysis()
    test_blast_radius()
    test_timeline()
    print("\n🎉 All tests passed!")
