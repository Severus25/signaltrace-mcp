# 🚨 MCP DevOps — Kubernetes Incident Copilot

> **An intelligent MCP server that turns 60-minute incident triage into 60-second automated diagnosis.**

[![CI](https://github.com/YOUR_USERNAME/MCP_Devops/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/MCP_Devops/actions)
[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![MCP](https://img.shields.io/badge/protocol-MCP-purple.svg)](https://modelcontextprotocol.io)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## 💡 What This Does

When a pod fails or a service degrades in Kubernetes, engineers typically spend **30-60 minutes** manually:
- Inspecting pod logs across multiple replicas
- Comparing configuration changes between deployments
- Checking service connectivity and port mappings
- Cross-referencing known issue databases
- Correlating metrics with deployment timelines

**This MCP server automates that entire workflow.** It exposes diagnostic tools via the Model Context Protocol, enabling AI assistants (Claude, VS Code Copilot) to perform expert-level Kubernetes incident triage conversationally.

---

## 🎬 Demo

```bash
pip install -e ".[demo]"
python demo.py
```

**Ask the AI:**
> *"Why is this pod restart-looping after the latest release?"*

**It responds with:**
- ✅ **Root Cause:** Redis port mismatch (95% confidence)
- 📊 **Evidence:** Config diff + log correlation + service state
- 💥 **Blast Radius:** 2/3 pods down, 3 downstream services affected  
- 🔧 **Fix:** Revert REDIS_PORT from 6380→6379 (safe to auto-remediate)
- 📋 **Next Steps:** 5 prioritized safe diagnostic commands

---

## 🧰 MCP Tools (10 Tools)

| Tool | Category | Description |
|------|----------|-------------|
| `list_available_scenarios` | 🎭 Scenarios | List all incident scenarios available for investigation |
| `switch_scenario` | 🎭 Scenarios | Switch between different failure modes |
| `get_pod_status` | 🔍 Diagnostics | Pod health, restarts, container states, events |
| `fetch_pod_logs` | 🔍 Diagnostics | Application logs with error highlighting |
| `summarize_recent_failures` | 🔍 Diagnostics | Aggregate failure overview across namespace |
| `compare_env_configs` | 🔍 Diagnostics | Config diff with mismatch detection |
| `fetch_recent_deployment_changes` | 🔍 Diagnostics | Deployment history and change tracking |
| `identify_probable_root_cause` | 🧠 Analysis | Confidence-scored hypothesis ranking |
| `generate_safe_next_checks` | 🛡️ Safety | Safe actions only, dangerous ops blocked |
| `get_incident_timeline` | 📊 Correlation | Chronological event reconstruction |
| `get_cluster_metrics` | 📊 Correlation | Prometheus-style metrics correlation |
| `generate_incident_runbook` | 📝 Reporting | Auto-generated postmortem document |

## 📋 MCP Prompts (3 Workflows)

| Prompt | Use Case |
|--------|----------|
| `diagnose_incident` | Quick triage workflow — start here |
| `full_incident_report` | Complete postmortem generation |
| `compare_deployments` | What changed between releases |

---

## 🧠 Advanced Capabilities

### Root-Cause Hypothesis Engine
Multiple hypotheses ranked by confidence with supporting evidence chains:
```
#1 [95%] Port mismatch: REDIS_PORT=6380 but service on 6379
#2 [90%] Known Issue KI-2024-042: Redis port misconfiguration
```

### Blast Radius Assessment
```
Severity: CRITICAL
Affected: 2/3 pods (67%)
Impact: Full service degradation
Downstream: checkout-service, order-service, notification-service
```

### Safety Guardrails
```
✅ All suggestions are read-only and non-destructive
❌ BLOCKED: kubectl delete pod --all
❌ BLOCKED: kubectl scale --replicas=0
❌ BLOCKED: kubectl delete namespace
⚠️  Fixes require team lead approval
```

### Metrics Correlation
Simulated Prometheus-style time-series showing memory spikes, latency degradation, and error rate increases correlated with deployment timestamps.

### Incident Runbook Generation
Auto-produces a complete postmortem document with timeline, root cause, impact assessment, resolution steps, and prevention recommendations.

---

## 🎭 4 Incident Scenarios

| Scenario | Failure Type | Root Cause |
|----------|-------------|------------|
| `redis-port-mismatch` | CrashLoopBackOff | Config port doesn't match service |
| `oom-killed` | OOMKilled | Memory leak under traffic spike |
| `image-pull-backoff` | ImagePullBackOff | Registry migration without image push |
| `cascading-failure` | Partial outage | Timeout increase exhausts DB pool |

Each scenario includes realistic:
- Pod states and container details
- Application logs with timestamps
- Deployment history with change diffs
- Service definitions and endpoints
- Prometheus-style metrics over time
- Known issue pattern database

---

## 🚀 Quick Start

### Install

```bash
# Clone
git clone https://github.com/YOUR_USERNAME/MCP_Devops.git
cd MCP_Devops

# Install with demo dependencies
pip install -e ".[demo]"

# Run interactive demo
python demo.py

# Run tests
python tests/test_tools.py
```

### Connect to Claude Desktop

```json
{
  "mcpServers": {
    "k8s-incident-copilot": {
      "command": "python",
      "args": ["-m", "mcp_devops.server"],
      "cwd": "/path/to/MCP_Devops/src"
    }
  }
}
```

### Connect with `uv` (recommended)

```json
{
  "mcpServers": {
    "k8s-incident-copilot": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/MCP_Devops", "mcp-devops"]
    }
  }
}
```

### Connect to VS Code (Copilot Chat)

Add to `.vscode/mcp.json`:
```json
{
  "servers": {
    "k8s-incident-copilot": {
      "command": "python",
      "args": ["-m", "mcp_devops.server"],
      "cwd": "${workspaceFolder}/src"
    }
  }
}
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  MCP Client (Claude / VS Code)               │
└──────────────────────────────┬──────────────────────────────┘
                               │ Model Context Protocol (stdio)
┌──────────────────────────────▼──────────────────────────────┐
│                    MCP DevOps Server                          │
│                                                              │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────────┐ │
│  │   10 Tools  │  │  3 Prompts   │  │  Scenario Engine   │ │
│  │             │  │              │  │                    │ │
│  │ • Pod Status│  │ • Diagnose   │  │ • 4 failure modes  │ │
│  │ • Logs      │  │ • Report     │  │ • Hot-swappable    │ │
│  │ • Configs   │  │ • Compare    │  │ • Extensible       │ │
│  │ • Root Cause│  │              │  │                    │ │
│  │ • Metrics   │  │              │  │                    │ │
│  │ • Runbook   │  │              │  │                    │ │
│  └─────────────┘  └──────────────┘  └────────────────────┘ │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │              Analysis Engine                             │ │
│  │  • Hypothesis ranking    • Confidence scoring           │ │
│  │  • Blast radius calc     • Pattern matching             │ │
│  │  • Timeline builder      • Known issue correlation      │ │
│  │  • Metrics correlation   • Runbook generation           │ │
│  └─────────────────────────────────────────────────────────┘ │
│                                                              │
│  ┌─────────────────────────────────────────────────────────┐ │
│  │        Data Layer (Simulated Kubernetes State)           │ │
│  │  • Pods, events, logs   • Deployments & revisions       │ │
│  │  • ConfigMaps & diffs   • Services & endpoints          │ │
│  │  • Prometheus metrics   • Known issue database          │ │
│  └─────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
MCP_Devops/
├── pyproject.toml              # Package config, dependencies, scripts
├── README.md                   # This file
├── CONTRIBUTING.md             # How to add scenarios & contribute
├── demo.py                     # Interactive rich CLI demo
├── .gitignore
├── .github/
│   ├── workflows/ci.yml        # CI pipeline (Python 3.10-3.12)
│   └── ISSUE_TEMPLATE/         # Bug reports & scenario requests
├── src/mcp_devops/
│   ├── __init__.py
│   ├── server.py               # MCP server (tools + prompts)
│   ├── simulator.py            # Multi-scenario data provider
│   └── analysis/
│       ├── engine.py           # Root cause + blast radius engine
│       └── timeline.py         # Incident timeline reconstruction
├── sample_data/
│   ├── failing_deployment.json # Redis port mismatch scenario
│   ├── oom_killed.json         # OOM under traffic spike
│   ├── image_pull_backoff.json # Registry migration failure
│   └── cascading_failure.json  # DB pool exhaustion cascade
└── tests/
    └── test_tools.py           # Unit tests (7 test cases)
```

---

## 🛡️ Design Principles

| Principle | Implementation |
|-----------|---------------|
| **Safety First** | All suggestions read-only; dangerous ops explicitly blocked |
| **Confidence-Gated** | Only recommend rollback when confidence ≥ 85% |
| **Evidence-Based** | Every hypothesis backed by specific log lines, config values, or metrics |
| **Blast-Radius Aware** | Always shows how many services/pods are affected |
| **Guardrailed** | Mutations require explicit approval; no auto-remediation without gates |
| **Extensible** | Add new scenarios by dropping a JSON file + registering it |

---

## 🔮 Future Roadmap

- [ ] Real Kubernetes cluster integration (kubeconfig-based)
- [ ] Prometheus/Grafana live metrics ingestion
- [ ] PagerDuty/OpsGenie integration for incident context
- [ ] Multi-cluster correlation
- [ ] ML-based anomaly detection on metrics
- [ ] Slack/Teams notification of diagnosis results
- [ ] GitOps integration (ArgoCD/Flux deployment tracking)

---

## 📄 License

MIT — see [LICENSE](LICENSE) for details.
