"""NIAID Data MCP server — initialization and deployment entry point."""

import os

from fastmcp import FastMCP

from niaid_data_mcp.prompts import register_prompts
from niaid_data_mcp.routes import register_routes
from niaid_data_mcp.tools import register_tools

mcp = FastMCP("niaid_data_mcp")

register_routes(mcp)
register_tools(mcp)
register_prompts(mcp)

# ASGI app for uvicorn / Databricks App deployments
app = mcp.http_app(stateless_http=True)


def main() -> None:
    """Start the MCP server using the appropriate transport."""
    port_str = os.environ.get("DATABRICKS_APP_PORT") or os.environ.get("PORT")
    if port_str:
        import uvicorn

        uvicorn.run(app, host="0.0.0.0", port=int(port_str))
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
