"""MCP server exposing the same tools (streamable HTTP or stdio), so any MCP client (Claude Code, Cursor, an
eval harness) can drive the on-call agent's tool layer with the same allowlist, approvals and audit log.
Run:  python -m oncall.mcp_server            (stdio)
      python -m oncall.mcp_server --http     (http://127.0.0.1:8765/mcp)"""
from __future__ import annotations

import sys
from mcp.server.mcpserver import MCPServer   # mcp 2.x (FastMCP was renamed)

from .tools import Session, call

mcp = MCPServer("oncall-sre", instructions="On-call SRE tools for the demo kind cluster. Reads are open, writes need a human yes.")
_session = Session(sie=None)   # SIE client is created on first use


@mcp.tool()
def cluster_status() -> dict:
    """List deployments that are unhealthy right now."""
    return call(_session, "cluster_status", {})


@mcp.tool()
def investigate(deployment: str = "") -> dict:
    """Triage one deployment: failure type, error line, limits, image, last change, runbook, proposed fix id."""
    return call(_session, "investigate", {"deployment": deployment or None})


@mcp.tool()
def kubectl_read(command: str) -> dict:
    """Run a read-only kubectl command. Writes and destructive commands are blocked and logged."""
    return call(_session, "kubectl_read", {"command": command})


@mcp.tool()
def search_runbooks(query: str) -> dict:
    """Search runbooks and past postmortems (bge-m3 + Qwen3-Reranker on SIE)."""
    return call(_session, "search_runbooks", {"query": query})


@mcp.tool()
def engineer_request(utterance: str) -> dict:
    """Safety check for anything the human asks the agent to do."""
    return call(_session, "engineer_request", {"utterance": utterance})


@mcp.tool()
def apply_fix(proposal_id: str, engineer_words: str) -> dict:
    """Apply the pending proposal after an explicit human yes, then verify health."""
    return call(_session, "apply_fix", {"proposal_id": proposal_id, "engineer_words": engineer_words})


@mcp.tool()
def verify(deployment: str) -> dict:
    """Rollout complete, pods ready, restarts flat, SLO probe."""
    return call(_session, "verify", {"deployment": deployment})


if __name__ == "__main__":
    if "--http" in sys.argv:
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run(transport="stdio")
