"""The runbook search as an MCP server, and the page with the chat that uses it.

    python server.py        http://localhost:7107, MCP at /api/mcp
"""

import json
from pathlib import Path

from fastembed import TextEmbedding
from mcp.server.mcpserver import MCPServer
from starlette.responses import FileResponse

import assistant

HERE = Path(__file__).parent
PORT = 7107

mcp = MCPServer("runbooks", instructions="Runbooks for the alerts of the MERN application on EKS. Read only.")
model = TextEmbedding(assistant.MODEL)


@mcp.tool()
def search_runbooks(question: str) -> str:
    """Find the runbook sections that fit an alert or a problem. Give the text of the alert or describe the problem."""
    with assistant.connect() as db:
        found = assistant.search(db, model, question[:500])
    return json.dumps([{"runbook": file, "section": heading, "text": body} for file, heading, body, _ in found])


@mcp.tool()
def read_runbook(runbook: str) -> str:
    """Read one runbook from start to end. Take the name from search_runbooks, for example backend-unavailable.md."""
    with assistant.connect() as db:
        return assistant.runbook(db, runbook) or f"There is no runbook {runbook}. Search first."


@mcp.custom_route("/", methods=["GET"])
async def page(request):
    return FileResponse(HERE / "index.html")


if __name__ == "__main__":
    mcp.run(
        transport="streamable-http", host="127.0.0.1", port=PORT, streamable_http_path="/api/mcp", stateless_http=True
    )
