"""
Incident timeline reconstruction from events, logs, and deployment history.
"""

from datetime import datetime
from typing import Any


def build_timeline(
    pods: list[dict],
    logs: dict[str, list[str]],
    deployments: list[dict],
) -> list[dict[str, Any]]:
    """
    Reconstruct an incident timeline from all available signals.
    Returns chronologically sorted events with context.
    """
    events: list[dict[str, Any]] = []

    # Add deployment events
    for deploy in deployments:
        events.append({
            "timestamp": deploy.get("deployed_at", ""),
            "source": "deployment",
            "severity": "info",
            "message": f"Deployment '{deploy['name']}' revision {deploy.get('revision')} "
                       f"({deploy.get('image', 'unknown')}) by {deploy.get('deployed_by', 'unknown')}",
            "details": deploy.get("changes", []),
        })

    # Add pod events
    for pod in pods:
        for event in pod.get("events", []):
            severity = "warning" if event.get("type") == "Warning" else "info"
            events.append({
                "timestamp": event.get("timestamp", ""),
                "source": "pod_event",
                "severity": severity,
                "message": f"[{pod['name']}] {event.get('reason', '')}: {event.get('message', '')}",
            })

    # Add log entries (errors and fatals only for timeline)
    for pod_name, pod_logs in logs.items():
        for line in pod_logs:
            if any(level in line for level in ["[ERROR]", "[FATAL]", "[WARN]"]):
                # Extract timestamp from log line
                ts = line[:24] if len(line) > 24 else ""
                events.append({
                    "timestamp": ts,
                    "source": "application_log",
                    "severity": "error" if "[ERROR]" in line or "[FATAL]" in line else "warning",
                    "message": f"[{pod_name}] {line.strip()}",
                })

    # Sort by timestamp
    events.sort(key=lambda e: e.get("timestamp", ""))

    return events


def summarize_timeline(timeline: list[dict]) -> str:
    """Generate a human-readable incident timeline summary."""
    if not timeline:
        return "No timeline events available."

    lines = ["## Incident Timeline\n"]
    for event in timeline:
        ts = event["timestamp"][:19] if event["timestamp"] else "Unknown"
        icon = {"error": "🔴", "warning": "🟡", "info": "🔵"}.get(event["severity"], "⚪")
        lines.append(f"{icon} **{ts}** [{event['source']}] {event['message']}")
        if event.get("details"):
            for detail in event["details"]:
                lines.append(f"   - {detail}")

    return "\n".join(lines)
