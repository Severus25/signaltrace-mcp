"""
Interactive CLI Demo for MCP DevOps Incident Copilot.

Run this to see a live demonstration of the incident diagnosis workflow
with rich terminal output including colors, tables, panels, and progress bars.

Usage:
    python -m mcp_devops.demo
    # or
    python demo.py
"""

import json
import time
import sys
from pathlib import Path

# Add src to path if running directly
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).parent / "src"))

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.progress import Progress, SpinnerColumn, TextColumn
    from rich.markdown import Markdown
    from rich.syntax import Syntax
    from rich.columns import Columns
    from rich import box
    HAS_RICH = True
except ImportError:
    HAS_RICH = False

from mcp_devops.simulator import (
    get_pods, get_pod_logs, get_deployments, get_config_diff,
    get_services, get_known_issues, get_cluster_info, get_metrics,
    list_scenarios, set_active_scenario,
)
from mcp_devops.analysis.engine import analyze_root_cause, assess_blast_radius
from mcp_devops.analysis.timeline import build_timeline, summarize_timeline


def run_demo():
    if not HAS_RICH:
        print("=" * 60)
        print("  MCP DevOps Incident Copilot - Demo")
        print("  Install 'rich' for enhanced output: pip install rich")
        print("=" * 60)
        _run_plain_demo()
        return

    console = Console(force_terminal=True)

    # Header
    console.print()
    console.print(Panel.fit(
        "[bold red]🚨 MCP DevOps / Kubernetes Incident Copilot[/bold red]\n"
        "[dim]Automated incident diagnosis with root cause analysis[/dim]",
        border_style="red",
    ))
    console.print()

    # Show available scenarios
    console.print("[bold cyan]📋 Available Incident Scenarios:[/bold cyan]")
    scenarios = list_scenarios()
    scenario_table = Table(box=box.ROUNDED, show_header=True)
    scenario_table.add_column("Scenario", style="cyan")
    scenario_table.add_column("Description", style="white")
    for name, desc in scenarios.items():
        scenario_table.add_row(name, desc)
    console.print(scenario_table)
    console.print()

    # Run through default scenario
    console.print("[bold yellow]▶ Simulating incident: Redis Port Mismatch[/bold yellow]")
    console.print("[dim]An engineer asks: 'Why is this pod restart-looping after the latest release?'[/dim]")
    console.print()

    # Step 1: Pod Status
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("Checking pod status...", total=None)
        time.sleep(1)

    info = get_cluster_info()
    pods = get_pods(info["namespace"])

    pod_table = Table(title="Pod Status", box=box.ROUNDED, show_header=True)
    pod_table.add_column("Pod", style="white")
    pod_table.add_column("Status", justify="center")
    pod_table.add_column("Restarts", justify="center")
    pod_table.add_column("Ready", justify="center")
    pod_table.add_column("Age")

    for pod in pods:
        status_style = "green" if pod["status"] == "Running" else "red bold"
        status_icon = "✅" if pod["status"] == "Running" else "❌"
        pod_table.add_row(
            pod["name"][:45],
            f"[{status_style}]{status_icon} {pod['status']}[/{status_style}]",
            str(pod.get("restart_count", 0)),
            pod.get("ready", "?"),
            pod.get("age", "?"),
        )

    console.print(pod_table)
    console.print()

    # Step 2: Logs
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("Fetching pod logs...", total=None)
        time.sleep(0.8)

    failing_pod = next(p for p in pods if p["status"] != "Running")
    logs = get_pod_logs(failing_pod["name"])

    console.print(Panel(
        "\n".join(
            f"[red]{line}[/red]" if "[ERROR]" in line or "[FATAL]" in line
            else f"[yellow]{line}[/yellow]" if "[WARN]" in line
            else f"[dim]{line}[/dim]"
            for line in logs
        ),
        title=f"📜 Logs: {failing_pod['name'][:40]}",
        border_style="yellow",
    ))
    console.print()

    # Step 3: Config Diff
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("Comparing configurations...", total=None)
        time.sleep(0.8)

    diff = get_config_diff()
    prev = diff.get("previous", {})
    curr = diff.get("current", {})
    services = get_services()

    diff_table = Table(title="Configuration Changes", box=box.ROUNDED)
    diff_table.add_column("Key", style="cyan")
    diff_table.add_column("Previous", style="green")
    diff_table.add_column("Current", style="red")
    diff_table.add_column("Warning", style="yellow")

    for key in sorted(set(list(prev.keys()) + list(curr.keys()))):
        old_val = prev.get(key, "")
        new_val = curr.get(key, "")
        if old_val != new_val:
            warning = ""
            if "PORT" in key.upper():
                for svc_name, svc_info in services.items():
                    if key.split("_")[0].lower() in svc_name:
                        if str(svc_info.get("port")) != new_val:
                            warning = f"⚠️ Service on {svc_info['port']}!"
            diff_table.add_row(key, old_val, new_val, warning)

    console.print(diff_table)
    console.print()

    # Step 4: Root Cause Analysis
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        task = progress.add_task("Running root cause analysis...", total=None)
        time.sleep(1.5)

    all_logs = {}
    for pod in pods:
        pl = get_pod_logs(pod["name"])
        if "No logs available" not in pl[0]:
            all_logs[pod["name"]] = pl

    hypotheses = analyze_root_cause(pods, all_logs, diff, get_deployments(), services, get_known_issues())
    blast = assess_blast_radius(pods, services)

    # Blast Radius
    severity_color = {"critical": "red", "high": "yellow", "medium": "cyan"}.get(blast["severity"], "white")
    console.print(Panel(
        f"[bold {severity_color}]Severity: {blast['severity'].upper()}[/bold {severity_color}]\n"
        f"Affected: {blast['affected_pods']}/{blast['total_pods']} pods\n"
        f"Impact: {blast['service_impact']}\n"
        f"Downstream: {', '.join(blast.get('dependent_services', []))}",
        title="💥 Blast Radius",
        border_style=severity_color,
    ))
    console.print()

    # Hypotheses
    for i, h in enumerate(hypotheses):
        confidence_bar = "█" * int(h.confidence * 20) + "░" * (20 - int(h.confidence * 20))
        conf_color = "green" if h.confidence >= 0.9 else "yellow" if h.confidence >= 0.7 else "red"

        hyp_content = (
            f"[bold]Confidence:[/bold] [{conf_color}]{confidence_bar} {h.confidence:.0%}[/{conf_color}]\n"
            f"[bold]Category:[/bold] {h.category}\n"
            f"[bold]Blast Radius:[/bold] {h.blast_radius}\n\n"
            f"[bold]Evidence:[/bold]\n"
        )
        for ev in h.evidence:
            hyp_content += f"  • {ev}\n"
        hyp_content += f"\n[bold green]Recommendation:[/bold green] {h.recommendation}\n"
        hyp_content += f"[bold]Safe to auto-fix:[/bold] {'✅ Yes' if h.safe_to_auto_remediate else '❌ No (requires manual review)'}"

        console.print(Panel(
            hyp_content,
            title=f"🔍 Hypothesis #{i+1}: {h.title}",
            border_style="green" if i == 0 else "dim",
        ))
        console.print()

    # Step 5: Recommendation
    if hypotheses and hypotheses[0].confidence >= 0.85:
        top = hypotheses[0]
        console.print(Panel(
            f"[bold green]✅ ROLLBACK RECOMMENDED[/bold green]\n\n"
            f"[bold]Root Cause:[/bold] {top.title}\n"
            f"[bold]Confidence:[/bold] {top.confidence:.0%}\n"
            f"[bold]Action:[/bold] {top.recommendation}\n\n"
            f"[dim]Command:[/dim]\n"
            f"  kubectl rollout undo deployment/payments-api -n payments\n\n"
            f"[yellow]⚠️ Requires team lead approval before execution[/yellow]",
            title="🎯 Verdict",
            border_style="green",
            padding=(1, 2),
        ))

    console.print()
    console.print("[bold cyan]━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━[/bold cyan]")
    console.print("[bold]Demo complete![/bold] This MCP server exposes all these capabilities as tools.")
    console.print("Connect it to Claude Desktop or VS Code to use conversationally.")
    console.print()


def _run_plain_demo():
    """Fallback demo without rich library."""
    info = get_cluster_info()
    print(f"\nCluster: {info['cluster']}")
    print(f"Namespace: {info['namespace']}")
    print(f"Incident: {info['scenario']}")
    print()

    pods = get_pods(info["namespace"])
    print("=== Pod Status ===")
    for pod in pods:
        icon = "✅" if pod["status"] == "Running" else "❌"
        print(f"  {icon} {pod['name'][:45]} | {pod['status']} | restarts={pod.get('restart_count', 0)}")

    print("\n=== Root Cause Analysis ===")
    logs = {}
    for pod in pods:
        pl = get_pod_logs(pod["name"])
        if "No logs available" not in pl[0]:
            logs[pod["name"]] = pl

    hypotheses = analyze_root_cause(pods, logs, get_config_diff(), get_deployments(), get_services(), get_known_issues())
    for i, h in enumerate(hypotheses):
        print(f"\n  #{i+1} [{h.confidence:.0%}] {h.title}")
        print(f"      Category: {h.category}")
        print(f"      Recommendation: {h.recommendation}")

    print("\n✅ Demo complete!")


if __name__ == "__main__":
    run_demo()
