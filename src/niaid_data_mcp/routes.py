"""Custom HTTP routes for the NIAID Data MCP server."""

from fastmcp import FastMCP


def register_routes(mcp: FastMCP) -> None:
    """Register custom HTTP routes with the server."""

    @mcp.custom_route("/health", methods=["GET"])
    async def health_check(request):  # noqa: ANN001, ANN202
        """Health check endpoint."""
        from starlette.responses import JSONResponse

        return JSONResponse({"status": "ok", "server": "niaid_data_mcp"})
