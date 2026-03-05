"""Shared utilities for the NIAID Data MCP server."""

from typing import Any, Optional

import httpx

API_BASE_URL = "https://api.data.niaid.nih.gov/v1"
DEFAULT_TIMEOUT = 30.0


async def make_api_request(
    endpoint: str,
    params: Optional[dict[str, Any]] = None,
    method: str = "GET",
) -> dict[str, Any]:
    """Make an authenticated request to the NIAID Data Ecosystem API.

    Args:
        endpoint: API path relative to base URL (e.g., 'query').
        params: Query parameters to include in the request.
        method: HTTP method (default: GET).

    Returns:
        Parsed JSON response as a dict.

    Raises:
        httpx.HTTPStatusError: On non-2xx responses.
        httpx.TimeoutException: On request timeout.
    """
    url = f"{API_BASE_URL}/{endpoint}"
    # Remove None values so they are not sent as the string "None"
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT) as client:
        response = await client.request(method, url, params=clean_params)
        response.raise_for_status()
        return response.json()


def handle_api_error(e: Exception) -> str:
    """Return a clear, actionable error message for API failures."""
    if isinstance(e, httpx.HTTPStatusError):
        status = e.response.status_code
        if status == 400:
            try:
                detail = e.response.json().get("error", "Bad request")
            except Exception:
                detail = "Bad request"
            return (
                f"Error: Invalid query (HTTP 400). {detail}. "
                "Check your query syntax — use Elasticsearch query string format."
            )
        if status == 404:
            return "Error: Resource not found (HTTP 404). Verify the endpoint or identifier."
        if status == 429:
            return "Error: Rate limit exceeded (HTTP 429). Wait a moment before retrying."
        if status == 500:
            return "Error: NIAID API server error (HTTP 500). Try again later."
        return f"Error: API request failed with status {status}."
    if isinstance(e, httpx.TimeoutException):
        return (
            "Error: Request timed out. The query may be too broad — "
            "try adding filters or reducing 'size'."
        )
    if isinstance(e, httpx.ConnectError):
        return "Error: Could not connect to the NIAID Data API. Check network connectivity."
    return f"Error: Unexpected error ({type(e).__name__}): {e}"


def format_hits_markdown(hits: list[dict[str, Any]], total: int, offset: int) -> str:
    """Format query hits into a readable Markdown summary."""
    lines: list[str] = []

    showing_start = offset + 1
    showing_end = offset + len(hits)
    lines.append(f"**Total results:** {total:,}  ")
    lines.append(f"**Showing:** {showing_start}–{showing_end}\n")

    for i, hit in enumerate(hits, start=showing_start):
        name = hit.get("name") or hit.get("title") or hit.get("alternateName") or hit.get("_id", "Untitled")
        record_type = hit.get("@type", "Resource")
        record_id = hit.get("_id", "")
        score = hit.get("_score")

        lines.append(f"### {i}. {name}")
        lines.append(f"- **Type:** {record_type}")
        if record_id:
            lines.append(f"- **ID:** {record_id}")
        if score is not None:
            lines.append(f"- **Score:** {score:.2f}")

        description = hit.get("description") or hit.get("abstract")
        if description:
            # Truncate long descriptions
            if len(description) > 300:
                description = description[:300].rstrip() + "…"
            lines.append(f"- **Description:** {description}")

        url = hit.get("url")
        if url:
            lines.append(f"- **URL:** {url}")

        date = hit.get("date") or hit.get("datePublished") or hit.get("dateModified")
        if date:
            lines.append(f"- **Date:** {date}")

        lines.append("")

    return "\n".join(lines)


def parse_facet_terms(facet: dict[str, Any]) -> list[tuple[str, int]]:
    """Extract (term, count) pairs from a BioThings facet entry.

    The NIAID API uses BioThings format: {terms: [{term: ..., count: ...}]}
    rather than Elasticsearch's {buckets: [{key: ..., doc_count: ...}]}.
    """
    # BioThings format
    terms = facet.get("terms", [])
    if terms:
        return [(t.get("term", ""), t.get("count", 0)) for t in terms]
    # Elasticsearch format fallback
    buckets = facet.get("buckets", [])
    return [(b.get("key", ""), b.get("doc_count", 0)) for b in buckets]


def format_aggs_markdown(aggs: dict[str, Any]) -> str:
    """Format aggregation facets into a readable Markdown section."""
    lines = ["## Aggregations\n"]
    for field, facet in aggs.items():
        terms = parse_facet_terms(facet)
        if not terms:
            continue
        lines.append(f"### {field}")
        for term, count in terms:
            lines.append(f"- {term}: {count:,}")
        lines.append("")
    return "\n".join(lines)
