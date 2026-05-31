# Contributing to MCP DevOps Incident Copilot

Thank you for your interest in contributing! 🎉

## Quick Start

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/MCP_Devops.git
cd MCP_Devops

# Install in development mode
pip install -e .
pip install rich pytest

# Run tests
python tests/test_tools.py

# Run the demo
python demo.py
```

## Adding a New Incident Scenario

1. Create a JSON file in `sample_data/` following the existing format
2. Register it in `src/mcp_devops/simulator.py` → `AVAILABLE_SCENARIOS`
3. Ensure the analysis engine handles your failure pattern in `src/mcp_devops/analysis/engine.py`
4. Add test cases in `tests/test_tools.py`
5. Update the README with the new scenario

### Scenario JSON Structure

```json
{
  "cluster": "cluster-name",
  "namespace": "namespace",
  "scenario": "One-line description",
  "timestamp": "ISO8601",
  "pods": [...],
  "logs": {...},
  "recent_deployments": [...],
  "config_diff": {...},
  "services": {...},
  "metrics": {...},
  "known_issues": [...]
}
```

## Code Style

- Use type hints for all function signatures
- Add docstrings to all public functions
- Keep tools focused - one diagnostic action per tool
- All suggested actions must be safe (read-only) by default

## Safety Principles

This project follows strict safety guardrails:
- Never suggest destructive operations without explicit approval flags
- Always include confidence scores with recommendations
- Block dangerous patterns (mass deletes, scale-to-zero) explicitly
- Require approval gates for any mutation
