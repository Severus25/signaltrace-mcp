"""
Root cause analysis engine with confidence scoring and blast radius assessment.
"""

import re
from dataclasses import dataclass, field
from typing import Any

from . import timeline as tl


@dataclass
class Hypothesis:
    """A ranked root-cause hypothesis."""
    title: str
    confidence: float  # 0.0 - 1.0
    evidence: list[str] = field(default_factory=list)
    category: str = "unknown"
    blast_radius: str = "unknown"
    recommendation: str = ""
    safe_to_auto_remediate: bool = False


def analyze_root_cause(
    pods: list[dict],
    logs: dict[str, list[str]],
    config_diff: dict,
    deployments: list[dict],
    services: dict,
    known_issues: list[dict],
) -> list[Hypothesis]:
    """
    Analyze available signals and produce ranked root-cause hypotheses.
    """
    hypotheses: list[Hypothesis] = []

    # Check for config mismatches
    hypotheses.extend(_check_config_mismatch(config_diff, logs, services))

    # Check for known issue patterns
    hypotheses.extend(_check_known_issues(logs, known_issues))

    # Check for resource issues
    hypotheses.extend(_check_resource_issues(pods))

    # Check for image pull issues
    hypotheses.extend(_check_image_issues(pods))

    # Sort by confidence descending
    hypotheses.sort(key=lambda h: h.confidence, reverse=True)
    return hypotheses


def _check_config_mismatch(
    config_diff: dict, logs: dict[str, list[str]], services: dict
) -> list[Hypothesis]:
    """Detect configuration mismatches between app config and actual services."""
    hypotheses = []

    if not config_diff:
        return hypotheses

    prev = config_diff.get("previous", {})
    curr = config_diff.get("current", {})
    changed_keys = {k for k in curr if curr.get(k) != prev.get(k)}

    # Check port mismatches against actual services
    for key in changed_keys:
        if "PORT" in key.upper():
            service_name = key.split("_")[0].lower()
            for svc_name, svc_info in services.items():
                if service_name in svc_name:
                    actual_port = str(svc_info.get("port", ""))
                    configured_port = curr[key]
                    if actual_port and configured_port != actual_port:
                        evidence = [
                            f"Config '{key}' changed from {prev.get(key)} to {configured_port}",
                            f"Service '{svc_name}' is actually running on port {actual_port}",
                            f"Port mismatch: app expects {configured_port}, service offers {actual_port}",
                        ]
                        # Check logs for connection errors
                        for pod_logs in logs.values():
                            for line in pod_logs:
                                if "connection refused" in line.lower() and configured_port in line:
                                    evidence.append(f"Log confirms: {line.strip()}")
                                    break

                        hypotheses.append(Hypothesis(
                            title=f"Port mismatch: {key} set to {configured_port} but {svc_name} runs on {actual_port}",
                            confidence=0.95,
                            evidence=evidence,
                            category="config_mismatch",
                            blast_radius="high - all pods using this config are affected",
                            recommendation=f"Revert {key} from {configured_port} to {actual_port} in ConfigMap '{config_diff.get('configmap', 'unknown')}'",
                            safe_to_auto_remediate=True,
                        ))

    return hypotheses


def _check_known_issues(
    logs: dict[str, list[str]], known_issues: list[dict]
) -> list[Hypothesis]:
    """Match log patterns against known issues database."""
    hypotheses = []

    all_logs = "\n".join(line for lines in logs.values() for line in lines)

    for issue in known_issues:
        pattern = issue.get("pattern", "")
        if pattern and re.search(pattern, all_logs, re.IGNORECASE):
            hypotheses.append(Hypothesis(
                title=f"Known Issue {issue['id']}: {issue['title']}",
                confidence=0.90,
                evidence=[
                    f"Log pattern matched: {pattern}",
                    f"Previous occurrences: {issue.get('occurrences', 'unknown')}",
                    f"Known resolution: {issue.get('resolution', 'N/A')}",
                ],
                category="known_issue",
                blast_radius="medium - affects services dependent on misconfigured resource",
                recommendation=issue.get("resolution", "Review known issue documentation"),
                safe_to_auto_remediate=True,
            ))

    return hypotheses


def _check_resource_issues(pods: list[dict]) -> list[Hypothesis]:
    """Check for OOMKilled or resource exhaustion."""
    for pod in pods:
        for container in pod.get("containers", []):
            last_state = container.get("last_state", {}).get("terminated", {})
            if last_state.get("reason") == "OOMKilled":
                return [Hypothesis(
                    title="Container OOMKilled - memory limit exceeded",
                    confidence=0.85,
                    evidence=[
                        f"Container '{container['name']}' was OOMKilled",
                        f"Memory limit: {container.get('resources', {}).get('limits', {}).get('memory', 'unknown')}",
                    ],
                    category="resource_exhaustion",
                    blast_radius="medium - affects this deployment's pods",
                    recommendation="Increase memory limits or investigate memory leak",
                    safe_to_auto_remediate=False,
                )]
    return []


def _check_image_issues(pods: list[dict]) -> list[Hypothesis]:
    """Check for image pull failures."""
    for pod in pods:
        for event in pod.get("events", []):
            if "pull" in event.get("reason", "").lower() and event.get("type") == "Warning":
                return [Hypothesis(
                    title="Image pull failure",
                    confidence=0.80,
                    evidence=[f"Event: {event['message']}"],
                    category="image_issue",
                    blast_radius="high - no pods can start with this image",
                    recommendation="Verify image exists in registry and credentials are valid",
                    safe_to_auto_remediate=False,
                )]
    return []


def assess_blast_radius(pods: list[dict], services: dict) -> dict[str, Any]:
    """Assess the blast radius of the current incident."""
    affected_pods = [p for p in pods if p.get("status") != "Running"]
    healthy_pods = [p for p in pods if p.get("status") == "Running"]

    total = len(pods)
    affected = len(affected_pods)

    severity = "critical" if affected / max(total, 1) > 0.5 else "high" if affected > 1 else "medium"

    return {
        "severity": severity,
        "affected_pods": affected,
        "total_pods": total,
        "healthy_pods": len(healthy_pods),
        "service_impact": "Full outage" if affected == total else f"Degraded ({affected}/{total} pods down)",
        "affected_pod_names": [p["name"] for p in affected_pods],
        "dependent_services": _identify_dependents(services),
    }


def _identify_dependents(services: dict) -> list[str]:
    """Identify services that may be affected downstream."""
    # In a real system, this would query service mesh / dependency graph
    return ["checkout-service", "order-service", "notification-service"]
