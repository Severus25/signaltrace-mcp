"""
MCP DevOps / Kubernetes Incident Copilot - Main Server

Exposes tools for diagnosing failed deployments, pod crashes,
config issues, and environment mismatches via the Model Context Protocol.

Features:
- Multi-scenario support (4 realistic incident types)
- Root cause analysis with confidence scoring
- Blast radius assessment
- Incident timeline reconstruction
- Safe action suggestions with guardrails
- Runbook generation
- Simulated metrics correlation
- MCP Prompts for common incident workflows
"""

import json
from datetime import datetime
from mcp.server.fastmcp import FastMCP

from .simulator import (
    get_pods,
    get_pod_logs,
    get_events,
    get_deployments,
    get_config_diff,
    get_services,
    get_known_issues,
    get_cluster_info,
    get_metrics,
    list_scenarios,
    set_active_scenario,
    get_active_scenario_name,
)
from .analysis.engine import analyze_root_cause, assess_blast_radius
from .analysis.timeline import build_timeline, summarize_timeline

mcp = FastMCP(
    "MCP DevOps - Kubernetes Incident Copilot",
    instructions=(
        "You are a Kubernetes incident response copilot. Help engineers diagnose "
        "pod crashes, failed deployments, config mismatches, and service degradation. "
        "Always start with get_pod_status or summarize_recent_failures, then drill down. "
        "Use identify_probable_root_cause for automated diagnosis. "
        "Never suggest destructive actions without explicit approval."
    ),
)


# ─────────────────────────────────────────────────────────────────────────────
# SCENARIO MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────


@mcp.tool()
def switch_scenario(scenario_name: str) -> str:
    """
    Switch the active incident scenario for investigation.
    Available scenarios demonstrate different failure modes.

    Args:
        scenario_name: One of: redis-port-mismatch, oom-killed, image-pull-backoff, cascading-failure
    """
    return set_active_scenario(scenario_name)


@mcp.tool()
def list_available_scenarios() -> str:
    """
    List all available incident scenarios that can be investigated.
    Each scenario represents a different real-world Kubernetes failure mode.
    """
    scenarios = list_scenarios()
    result = {"active": get_active_scenario_name(), "available": []}
    for name, description in scenarios.items():
        active_marker = " 👈 ACTIVE" if name == get_active_scenario_name() else ""
        result["available"].append({
            "name": name,
            "description": description,
            "active": name == get_active_scenario_name(),
        })
    return json.dumps(result, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
# CORE DIAGNOSTIC TOOLS
# ─────────────────────────────────────────────────────────────────────────────


@mcp.tool()
def get_pod_status(namespace: str | None = None, pod_name: str | None = None) -> str:
    """
    Get current pod status including health, restart counts, container states, and recent events.

    Args:
        namespace: Kubernetes namespace to inspect (uses active scenario's namespace if omitted)
        pod_name: Optional specific pod name. If omitted, shows all pods in namespace.
    """
    info = get_cluster_info()
    ns = namespace or info["namespace"]
    pods = get_pods(ns)

    if pod_name:
        pods = [p for p in pods if p["name"] == pod_name]
        if not pods:
            return f"Pod '{pod_name}' not found in namespace '{ns}'"

    results = []
    for pod in pods:
        status_icon = "✅" if pod["status"] == "Running" else "❌"
        result = {
            "name": pod["name"],
            "status": f"{status_icon} {pod['status']}",
            "ready": pod.get("ready", "unknown"),
            "restarts": pod.get("restart_count", 0),
            "age": pod.get("age", "unknown"),
            "node": pod.get("node", "unknown"),
        }

        containers = pod.get("containers", [])
        if containers:
            result["containers"] = []
            for c in containers:
                container_info = {
                    "name": c["name"],
                    "image": c.get("image", "unknown"),
                    "state": c.get("state", "unknown"),
                    "reason": c.get("reason", ""),
                }
                if c.get("last_state"):
                    container_info["last_termination"] = c["last_state"]
                if c.get("resources"):
                    container_info["resources"] = c["resources"]
                result["containers"].append(container_info)

        events = pod.get("events", [])
        if events:
            result["recent_events"] = events[-5:]

        results.append(result)

    return json.dumps(results, indent=2)


@mcp.tool()
def fetch_pod_logs(pod_name: str, lines: int = 50) -> str:
    """
    Fetch recent logs from a specific pod. Useful for identifying error messages and crash reasons.

    Args:
        pod_name: Name of the pod to get logs from
        lines: Number of recent log lines to retrieve (default: 50)
    """
    logs = get_pod_logs(pod_name, lines)
    return "\n".join(logs)


@mcp.tool()
def summarize_recent_failures(namespace: str | None = None) -> str:
    """
    Aggregate and summarize recent failures across the namespace.
    Shows failing pods, error patterns, failure frequency, and severity assessment.

    Args:
        namespace: Kubernetes namespace to analyze (uses active scenario's namespace if omitted)
    """
    info = get_cluster_info()
    ns = namespace or info["namespace"]
    pods = get_pods(ns)
    failing_pods = [p for p in pods if p.get("status") != "Running"]

    if not failing_pods:
        return f"✅ No failing pods in namespace '{ns}'"

    summary = {
        "cluster": info["cluster"],
        "namespace": ns,
        "incident": info["scenario"],
        "total_pods": len(pods),
        "failing_pods": len(failing_pods),
        "healthy_pods": len(pods) - len(failing_pods),
        "failure_rate": f"{len(failing_pods)/len(pods)*100:.0f}%",
        "failures": [],
    }

    for pod in failing_pods:
        failure = {
            "pod": pod["name"],
            "status": pod["status"],
            "restarts": pod.get("restart_count", 0),
            "age": pod.get("age", "unknown"),
        }

        events = pod.get("events", [])
        warnings = [e for e in events if e.get("type") == "Warning"]
        if warnings:
            failure["last_warning"] = warnings[-1].get("message", "")

        summary["failures"].append(failure)

    # Get error patterns from logs
    error_lines = []
    for pod in failing_pods:
        logs = get_pod_logs(pod["name"])
        error_lines.extend(
            line for line in logs if "[ERROR]" in line or "[FATAL]" in line
        )

    if error_lines:
        summary["error_patterns"] = error_lines

    return json.dumps(summary, indent=2)


@mcp.tool()
def compare_env_configs(show_unchanged: bool = False) -> str:
    """
    Compare environment configurations between the current and previous deployment.
    Highlights what changed, flags potential mismatches with actual service state.

    Args:
        show_unchanged: If True, show all config values. If False, only show changes.
    """
    diff = get_config_diff()
    if not diff:
        return "No configuration diff available"

    prev = diff.get("previous", {})
    curr = diff.get("current", {})
    services = get_services()

    result = {
        "configmap": diff.get("configmap", "unknown"),
        "changes": [],
        "unchanged": [],
        "warnings": [],
    }

    all_keys = set(list(prev.keys()) + list(curr.keys()))
    for key in sorted(all_keys):
        old_val = prev.get(key, "<not set>")
        new_val = curr.get(key, "<removed>")

        if old_val != new_val:
            change = {"key": key, "previous": old_val, "current": new_val}

            # Flag port mismatches
            if "PORT" in key.upper():
                service_prefix = key.split("_")[0].lower()
                for svc_name, svc_info in services.items():
                    if service_prefix in svc_name:
                        actual_port = str(svc_info.get("port", ""))
                        if actual_port and new_val != actual_port:
                            change["warning"] = (
                                f"⚠️ MISMATCH: Config says {new_val} but "
                                f"service '{svc_name}' runs on port {actual_port}"
                            )
                            result["warnings"].append(change["warning"])

            result["changes"].append(change)
        elif show_unchanged:
            result["unchanged"].append({"key": key, "value": old_val})

    return json.dumps(result, indent=2)


@mcp.tool()
def fetch_recent_deployment_changes(limit: int = 5) -> str:
    """
    Show recent deployment changes including image versions, config updates,
    who deployed, and what changed.

    Args:
        limit: Max number of recent deployments to show (default: 5)
    """
    deployments = get_deployments()[:limit]

    if not deployments:
        return "No recent deployments found"

    results = []
    for deploy in deployments:
        entry = {
            "name": deploy["name"],
            "revision": deploy.get("revision"),
            "image": deploy.get("image"),
            "deployed_at": deploy.get("deployed_at"),
            "deployed_by": deploy.get("deployed_by"),
            "replicas": deploy.get("replicas"),
            "status": deploy.get("status", "unknown"),
        }
        if deploy.get("changes"):
            entry["changes"] = deploy["changes"]
        results.append(entry)

    return json.dumps(results, indent=2)


# ─────────────────────────────────────────────────────────────────────────────
# ADVANCED ANALYSIS TOOLS
# ─────────────────────────────────────────────────────────────────────────────


@mcp.tool()
def identify_probable_root_cause() -> str:
    """
    Analyze all available signals (logs, configs, events, known issues, metrics) to identify
    the most probable root cause of the current incident.

    Returns ranked hypotheses with:
    - Confidence scores (0-100%)
    - Supporting evidence
    - Blast radius assessment
    - Remediation recommendations
    - Safety assessment for auto-remediation
    """
    info = get_cluster_info()
    pods = get_pods(info["namespace"])
    logs = {}
    for pod in pods:
        pod_logs = get_pod_logs(pod["name"])
        if pod_logs and "No logs available" not in pod_logs[0]:
            logs[pod["name"]] = pod_logs

    config_diff = get_config_diff()
    deployments = get_deployments()
    services = get_services()
    known_issues = get_known_issues()

    hypotheses = analyze_root_cause(pods, logs, config_diff, deployments, services, known_issues)
    blast = assess_blast_radius(pods, services)

    if not hypotheses:
        return json.dumps({
            "status": "inconclusive",
            "message": "Unable to determine root cause from available signals. Manual investigation recommended.",
            "blast_radius": blast,
        }, indent=2)

    result = {
        "incident_summary": info["scenario"],
        "cluster": info["cluster"],
        "namespace": info["namespace"],
        "analysis_timestamp": datetime.now().isoformat(),
        "blast_radius": blast,
        "hypotheses": [],
        "rollback_recommended": False,
    }

    for i, h in enumerate(hypotheses):
        entry = {
            "rank": i + 1,
            "title": h.title,
            "confidence": f"{h.confidence:.0%}",
            "confidence_raw": h.confidence,
            "category": h.category,
            "evidence": h.evidence,
            "blast_radius": h.blast_radius,
            "recommendation": h.recommendation,
            "safe_to_auto_remediate": h.safe_to_auto_remediate,
        }
        result["hypotheses"].append(entry)

    top = hypotheses[0]
    if top.confidence >= 0.85 and top.safe_to_auto_remediate:
        result["rollback_recommended"] = True
        result["rollback_reason"] = (
            f"High confidence ({top.confidence:.0%}) root cause identified with safe remediation path. "
            f"Recommendation: {top.recommendation}"
        )

    return json.dumps(result, indent=2)


@mcp.tool()
def generate_safe_next_checks() -> str:
    """
    Generate a prioritized list of safe diagnostic checks an engineer should perform next.
    All suggestions are read-only and non-destructive.
    Includes guardrails that explicitly block dangerous operations.
    """
    info = get_cluster_info()
    pods = get_pods(info["namespace"])
    logs = {}
    for pod in pods:
        pod_logs = get_pod_logs(pod["name"])
        if pod_logs and "No logs available" not in pod_logs[0]:
            logs[pod["name"]] = pod_logs

    config_diff = get_config_diff()
    services = get_services()
    known_issues = get_known_issues()
    deployments = get_deployments()

    hypotheses = analyze_root_cause(
        pods, logs, config_diff, deployments, services, known_issues
    )

    checks = {
        "scenario": info["scenario"],
        "safe_checks": [],
        "recommended_fix": None,
        "unsafe_actions_blocked": [],
        "guardrails": [
            "❌ Do NOT delete pods in production without approval",
            "❌ Do NOT scale down healthy services",
            "❌ Do NOT modify secrets without change ticket",
            "❌ Do NOT force-push config changes without peer review",
            "✅ All suggested checks below are read-only and non-destructive",
        ],
    }

    if hypotheses:
        top = hypotheses[0]

        if top.category == "config_mismatch":
            checks["safe_checks"] = [
                {"priority": 1, "action": "Verify target service port", "command": f"kubectl get svc -n {info['namespace']} -o wide", "purpose": "Confirm actual port services are listening on", "risk": "none"},
                {"priority": 2, "action": "Check ConfigMap values", "command": f"kubectl get configmap -n {info['namespace']} -o yaml", "purpose": "Verify live config matches expected", "risk": "none"},
                {"priority": 3, "action": "Test connectivity from debug pod", "command": "kubectl run debug --rm -it --image=busybox -- nc -zv <service> <port>", "purpose": "Verify network path to service", "risk": "low (ephemeral pod)"},
                {"priority": 4, "action": "Check deployment rollout history", "command": f"kubectl rollout history deployment -n {info['namespace']}", "purpose": "Identify which revision introduced the change", "risk": "none"},
                {"priority": 5, "action": "Review triggering PR/commit", "command": "gh pr view <PR_NUMBER>", "purpose": "Check if change was intentional", "risk": "none"},
            ]
        elif top.category == "resource_exhaustion":
            checks["safe_checks"] = [
                {"priority": 1, "action": "Check current memory usage", "command": "kubectl top pods -n " + info['namespace'], "purpose": "See live resource consumption", "risk": "none"},
                {"priority": 2, "action": "Review resource limits", "command": f"kubectl get pods -n {info['namespace']} -o jsonpath='{{.items[*].spec.containers[*].resources}}'", "purpose": "Check if limits are too low", "risk": "none"},
                {"priority": 3, "action": "Check for memory leak indicators", "command": "kubectl logs <pod> --since=1h | grep -i 'memory\\|heap\\|gc'", "purpose": "Find memory-related log entries", "risk": "none"},
                {"priority": 4, "action": "Review HPA settings", "command": f"kubectl get hpa -n {info['namespace']}", "purpose": "Check if auto-scaling could help", "risk": "none"},
            ]
        elif top.category == "image_issue":
            checks["safe_checks"] = [
                {"priority": 1, "action": "Verify image exists in registry", "command": "docker manifest inspect <image>:<tag>", "purpose": "Confirm image is available", "risk": "none"},
                {"priority": 2, "action": "Check image pull secrets", "command": f"kubectl get secrets -n {info['namespace']} --field-selector type=kubernetes.io/dockerconfigjson", "purpose": "Verify registry credentials exist", "risk": "none"},
                {"priority": 3, "action": "Test registry access from node", "command": "kubectl debug node/<node> -it --image=busybox -- wget -q -O- <registry>/v2/", "purpose": "Verify network access to registry", "risk": "low"},
            ]
        elif top.category == "known_issue":
            checks["safe_checks"] = [
                {"priority": 1, "action": "Review known issue documentation", "command": f"# See known issue: {top.evidence[0] if top.evidence else 'N/A'}", "purpose": "Confirm pattern matches", "risk": "none"},
                {"priority": 2, "action": "Check if fix was previously applied", "command": f"kubectl get configmap -n {info['namespace']} -o yaml | grep -i 'port\\|host'", "purpose": "Verify current state", "risk": "none"},
                {"priority": 3, "action": "Validate the known resolution", "command": "# Follow resolution steps from known issue database", "purpose": "Apply tested fix", "risk": "low"},
            ]

        if top.safe_to_auto_remediate and top.confidence >= 0.85:
            checks["recommended_fix"] = {
                "action": top.recommendation,
                "confidence": f"{top.confidence:.0%}",
                "rollback_command": f"kubectl rollout undo deployment -n {info['namespace']}",
                "requires_approval": True,
                "note": "⚠️ Requires team lead approval before execution.",
            }

    checks["unsafe_actions_blocked"] = [
        {"action": f"kubectl delete pod --all -n {info['namespace']}", "reason": "Mass pod deletion causes extended outage", "blocked": True},
        {"action": f"kubectl scale deployment --replicas=0 -n {info['namespace']}", "reason": "Removes all capacity", "blocked": True},
        {"action": "kubectl delete namespace", "reason": "Destroys entire namespace and all resources", "blocked": True},
        {"action": "kubectl apply -f (unreviewed manifest)", "reason": "Untested changes in production", "blocked": True},
    ]

    return json.dumps(checks, indent=2)


@mcp.tool()
def get_incident_timeline() -> str:
    """
    Reconstruct a chronological incident timeline from deployment events,
    pod events, and application logs. Helps understand the exact sequence
    of events that led to the current failure state.
    """
    info = get_cluster_info()
    pods = get_pods(info["namespace"])
    logs = {}
    for pod in pods:
        pod_logs = get_pod_logs(pod["name"])
        if pod_logs and "No logs available" not in pod_logs[0]:
            logs[pod["name"]] = pod_logs

    deployments = get_deployments()
    timeline = build_timeline(pods, logs, deployments)
    summary = summarize_timeline(timeline)

    return summary


@mcp.tool()
def get_cluster_metrics() -> str:
    """
    Retrieve simulated Prometheus-style metrics for the current incident.
    Shows memory usage, latency, request rates, error rates, and connection pools
    over time to help correlate the incident with system behavior.
    """
    metrics = get_metrics()
    info = get_cluster_info()

    if not metrics:
        return json.dumps({"message": "No metrics available for this scenario"})

    result = {
        "cluster": info["cluster"],
        "namespace": info["namespace"],
        "incident": info["scenario"],
        "metrics": {},
    }

    for metric_name, datapoints in metrics.items():
        if datapoints:
            values = [d["value"] for d in datapoints]
            result["metrics"][metric_name] = {
                "datapoints": datapoints,
                "summary": {
                    "min": min(values),
                    "max": max(values),
                    "latest": values[-1],
                    "trend": "increasing" if len(values) > 1 and values[-1] > values[0] else "decreasing",
                },
            }

    return json.dumps(result, indent=2)


@mcp.tool()
def generate_incident_runbook() -> str:
    """
    Auto-generate a structured incident runbook/postmortem from the current analysis.
    Includes timeline, root cause, impact, resolution steps, and prevention recommendations.
    Suitable for sharing with the team or attaching to an incident ticket.
    """
    info = get_cluster_info()
    pods = get_pods(info["namespace"])
    logs = {}
    for pod in pods:
        pod_logs = get_pod_logs(pod["name"])
        if pod_logs and "No logs available" not in pod_logs[0]:
            logs[pod["name"]] = pod_logs

    config_diff = get_config_diff()
    deployments = get_deployments()
    services = get_services()
    known_issues = get_known_issues()
    metrics = get_metrics()

    hypotheses = analyze_root_cause(pods, logs, config_diff, deployments, services, known_issues)
    blast = assess_blast_radius(pods, services)
    timeline = build_timeline(pods, logs, deployments)
    timeline_text = summarize_timeline(timeline)

    top = hypotheses[0] if hypotheses else None

    runbook = []
    runbook.append("# 🚨 Incident Runbook")
    runbook.append(f"\n**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    runbook.append(f"**Cluster:** {info['cluster']}")
    runbook.append(f"**Namespace:** {info['namespace']}")
    runbook.append(f"**Incident:** {info['scenario']}")

    # Severity
    runbook.append(f"\n## Severity: {blast['severity'].upper()}")
    runbook.append(f"- Affected pods: {blast['affected_pods']}/{blast['total_pods']}")
    runbook.append(f"- Service impact: {blast['service_impact']}")
    if blast.get('dependent_services'):
        runbook.append(f"- Downstream impact: {', '.join(blast['dependent_services'])}")

    # Root Cause
    runbook.append("\n## Root Cause Analysis")
    if top:
        runbook.append(f"**Primary Hypothesis:** {top.title}")
        runbook.append(f"**Confidence:** {top.confidence:.0%}")
        runbook.append(f"**Category:** {top.category}")
        runbook.append("\n**Evidence:**")
        for ev in top.evidence:
            runbook.append(f"- {ev}")
    else:
        runbook.append("Root cause could not be automatically determined.")

    # Timeline
    runbook.append(f"\n## Incident Timeline\n")
    runbook.append(timeline_text)

    # Resolution
    runbook.append("\n## Resolution Steps")
    if top and top.safe_to_auto_remediate:
        runbook.append(f"1. ✅ **Immediate fix:** {top.recommendation}")
        runbook.append(f"2. Verify service recovery: `kubectl get pods -n {info['namespace']} -w`")
        runbook.append(f"3. Monitor for 15 minutes to confirm stability")
        runbook.append(f"4. Update incident ticket with resolution")
    else:
        runbook.append("1. Manual investigation required - see safe checks below")
        runbook.append("2. Escalate to on-call senior engineer if not resolved in 30 minutes")

    # Prevention
    runbook.append("\n## Prevention Recommendations")
    runbook.append("- [ ] Add pre-deployment config validation to CI pipeline")
    runbook.append("- [ ] Create alerting rule for this failure pattern")
    runbook.append("- [ ] Update runbook with this incident's resolution")
    if top and "config" in top.category:
        runbook.append("- [ ] Implement config drift detection between declared and actual state")
        runbook.append("- [ ] Add integration tests that verify service connectivity after config changes")

    # Metrics summary
    if metrics:
        runbook.append("\n## Key Metrics at Time of Incident")
        for metric_name, datapoints in metrics.items():
            if datapoints:
                latest = datapoints[-1]
                runbook.append(f"- **{metric_name}:** {latest['value']} (at {latest['timestamp']})")

    return "\n".join(runbook)


# ─────────────────────────────────────────────────────────────────────────────
# MCP PROMPTS - Pre-built workflows for common incident scenarios
# ─────────────────────────────────────────────────────────────────────────────


@mcp.prompt()
def diagnose_incident() -> str:
    """Quick incident diagnosis workflow - start here when a pod is failing."""
    return """You are investigating a Kubernetes incident. Follow this workflow:

1. First, call `list_available_scenarios` to see what incident is active
2. Call `get_pod_status` to see the current state of all pods
3. Call `summarize_recent_failures` for a failure overview
4. Call `fetch_pod_logs` for the failing pod to see error messages
5. Call `identify_probable_root_cause` for automated analysis
6. Call `generate_safe_next_checks` for recommended next steps

Present findings clearly with:
- What's broken and since when
- Why it broke (root cause with confidence)
- What to do about it (safe actions only)
- Whether rollback is recommended"""


@mcp.prompt()
def full_incident_report() -> str:
    """Generate a complete incident report suitable for a postmortem."""
    return """Generate a comprehensive incident report by:

1. Call `get_incident_timeline` for chronological event sequence
2. Call `identify_probable_root_cause` for root cause analysis
3. Call `get_cluster_metrics` for performance data correlation
4. Call `compare_env_configs` to document configuration changes
5. Call `generate_incident_runbook` for the full structured report

Format the output as a professional incident postmortem with:
- Executive summary (2-3 sentences)
- Timeline of events
- Root cause with evidence
- Impact assessment (blast radius)
- Resolution steps taken
- Action items for prevention"""


@mcp.prompt()
def compare_deployments() -> str:
    """Compare current vs previous deployment to find what changed."""
    return """Investigate what changed between deployments:

1. Call `fetch_recent_deployment_changes` to see deployment history
2. Call `compare_env_configs` to diff configuration values
3. Call `get_cluster_metrics` to see before/after performance data

Highlight:
- Image version changes
- Configuration value changes (especially ports, hosts, timeouts)
- Any mismatches between config and actual service state
- Performance impact of the changes"""


def main():
    """Run the MCP server."""
    mcp.run()


if __name__ == "__main__":
    main()
