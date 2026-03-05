"""MCP tool registration for the NIAID Data MCP server."""

import json
from typing import Any

from fastmcp import FastMCP

from .models import GetInput, QueryInput, ResponseFormat, SummarizeInput
from .utils import format_aggs_markdown, format_hits_markdown, handle_api_error, make_api_request, parse_facet_terms


def register_tools(mcp: FastMCP) -> None:
    """Register all MCP tools with the server."""

    @mcp.tool(
        name="niaid_data_query",
        annotations={
            "title": "Query NIAID Data Ecosystem",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def niaid_data_query(params: QueryInput) -> str:
        """Search the NIAID Data Ecosystem for biomedical research resources.

        Queries the NIAID Data Ecosystem API (https://data.niaid.nih.gov), which
        indexes datasets, clinical studies, publications, and other research resources
        related to infectious and immune-mediated diseases funded or supported by NIAID.

        Supports Elasticsearch query string syntax for powerful full-text and
        field-specific searches. Results include datasets, clinical trials, repositories,
        computational tools, and more.

        Args:
            params (QueryInput): Validated input parameters containing:
                - q (str): Elasticsearch query string. Use '*' for all records.
                  Supports field-specific syntax: 'name:COVID', 'author.name:Smith',
                  '@type:Dataset', 'conditionsOfAccess:Open'. Default: '*'.
                - size (Optional[int]): Number of results per page (1-1000). Default: 10.
                - offset (Optional[int]): Results to skip for pagination. Default: 0.
                - sort (Optional[str]): Sort field; prefix with '-' for descending
                  (e.g., '-date'). Default: relevance score.
                - fields (Optional[str]): Comma-separated fields to return
                  (e.g., 'name,description,@type,date'). Returns all fields if omitted.
                - aggs (Optional[List[str]]): Fields to aggregate/facet by
                  (e.g., ['@type', 'conditionsOfAccess']). Useful for summarizing
                  result distributions without reading each record.
                - facet_size (Optional[int]): Max aggregation buckets per field. Default: 10.
                - explain (Optional[bool]): Include relevance score explanation.
                - response_format (ResponseFormat): 'markdown' (default) for readable
                  summaries or 'json' for complete structured data.

        Returns:
            str: Formatted search results.

            Markdown response includes:
            - Total result count and pagination info
            - For each hit: name, type, ID, score, description (truncated), URL, date
            - Aggregation summaries (if aggs requested)

            JSON response schema:
            {
                "total": int,           # Total matching records
                "count": int,           # Records in this response
                "offset": int,          # Current pagination offset
                "has_more": bool,       # Whether more results are available
                "next_offset": int | null,  # Offset for next page
                "took_ms": int,         # Query time in milliseconds
                "hits": [...],          # Full record objects from the API
                "aggregations": {...}   # Aggregation buckets (if requested)
            }

            Error response: "Error: <message with suggested fix>"

        Examples:
            - Use when: "Find open-access COVID-19 datasets"
              -> params with q='COVID-19 AND @type:Dataset AND conditionsOfAccess:Open'
            - Use when: "What types of resources are available?"
              -> params with q='*', aggs=['@type'], size=0
            - Use when: "Find datasets with access conditions distribution"
              -> params with q='@type:Dataset', aggs=['conditionsOfAccess'], size=5
            - Use when: "Search for malaria resources sorted by date"
              -> params with q='malaria', sort='-date', size=20
            - Use when: "Page through results" (after first call with offset=0, size=10)
              -> params with same q, offset=10, size=10

        Error Handling:
            - Returns "Error: Invalid query (HTTP 400)..." if query syntax is invalid
            - Returns "Error: Rate limit exceeded (HTTP 429)..." if too many requests
            - Returns "Error: Request timed out..." if query is too broad/slow
        """
        try:
            api_params: dict[str, Any] = {
                "q": params.q,
                "size": params.size,
                "from": params.offset,
            }

            if params.sort is not None:
                api_params["sort"] = params.sort
            if params.fields is not None:
                api_params["_source"] = params.fields
            if params.aggs is not None:
                api_params["aggs"] = ",".join(params.aggs)
                api_params["facet_size"] = params.facet_size
            if params.explain is not None:
                api_params["explain"] = str(params.explain).lower()

            data = await make_api_request("query", params=api_params)

            hits: list[dict[str, Any]] = data.get("hits", [])
            total: int = data.get("total", 0)
            took_ms: int = data.get("took", 0)
            agg_data: dict[str, Any] = data.get("facets", {})

            if params.response_format == ResponseFormat.JSON:
                has_more = total > (params.offset or 0) + len(hits)
                next_offset = (params.offset or 0) + len(hits) if has_more else None
                response = {
                    "total": total,
                    "count": len(hits),
                    "offset": params.offset,
                    "has_more": has_more,
                    "next_offset": next_offset,
                    "took_ms": took_ms,
                    "hits": hits,
                }
                if agg_data:
                    response["aggregations"] = agg_data
                return json.dumps(response, indent=2)

            # Markdown format
            if not hits and not agg_data:
                return f"No results found for query: `{params.q}`"

            sections: list[str] = []

            if hits:
                sections.append(
                    f"# NIAID Data Query: `{params.q}`\n\n"
                    + format_hits_markdown(hits, total, params.offset or 0)
                )

            if agg_data:
                sections.append(format_aggs_markdown(agg_data))

            sections.append(f"*Query completed in {took_ms} ms.*")
            return "\n\n".join(sections)

        except Exception as e:
            return handle_api_error(e)

    @mcp.tool(
        name="niaid_data_get",
        annotations={
            "title": "Get NIAID Data Record by ID",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def niaid_data_get(params: GetInput) -> str:
        """Fetch the complete record for a single NIAID Data Ecosystem resource by its ID.

        Retrieves all available fields for a specific resource using its unique identifier.
        Use this after niaid_data_query to get the full details of a record of interest.

        Args:
            params (GetInput): Validated input parameters containing:
                - id (str): Unique record identifier from the '_id' field of query results
                  (e.g., 'dde_373d5e89c734f65e').
                - response_format (ResponseFormat): 'json' (default) for the complete
                  raw record, or 'markdown' for a human-readable summary.

        Returns:
            str: The complete record data.

            JSON response: Full record object as returned by the API, including all
            available fields (name, description, author, date, url, conditionsOfAccess,
            measurementTechnique, species, funding, citation, etc.).

            Markdown response: Formatted summary with key fields highlighted.

            Error responses:
            - "Error: Record not found for ID '...'" if the ID does not exist
            - "Error: <message>" for API or network failures

        Examples:
            - Use when: "Get full details for dataset dde_373d5e89c734f65e"
              -> params with id='dde_373d5e89c734f65e'
            - Use when: After a query returns results and you need all fields for one record
              -> params with id=<_id from query hit>, response_format='json'
        """
        try:
            data = await make_api_request(
                "query",
                params={"q": f"_id:{params.id}", "size": 1},
            )

            hits: list[dict[str, Any]] = data.get("hits", [])
            if not hits:
                return f"Error: Record not found for ID '{params.id}'."

            record = hits[0]

            if params.response_format == ResponseFormat.JSON:
                return json.dumps(record, indent=2)

            # Markdown summary
            name = record.get("name") or record.get("title") or record.get("alternateName") or params.id
            lines: list[str] = [f"# {name}\n"]

            fields_to_show = [
                ("Type", "@type"),
                ("ID", "_id"),
                ("Description", "description"),
                ("Abstract", "abstract"),
                ("Date", "date"),
                ("URL", "url"),
                ("Conditions of Access", "conditionsOfAccess"),
                ("Collection Type", "collectionType"),
            ]
            for label, key in fields_to_show:
                val = record.get(key)
                if val:
                    lines.append(f"**{label}:** {val}")

            authors = record.get("author", [])
            if authors:
                author_names = [a.get("name", "") for a in authors if isinstance(a, dict) and a.get("name")]
                if author_names:
                    lines.append(f"**Authors:** {', '.join(author_names[:5])}")

            funding = record.get("funding", [])
            if funding:
                funders: list[str] = []
                for f in funding:
                    if not isinstance(f, dict):
                        continue
                    funder = f.get("funder", {})
                    if isinstance(funder, dict):
                        name = funder.get("name", "")
                        if name:
                            funders.append(name)
                    elif isinstance(funder, list):
                        for item in funder:
                            if isinstance(item, dict) and item.get("name"):
                                funders.append(item["name"])
                if funders:
                    lines.append(f"**Funders:** {', '.join(dict.fromkeys(funders))}")

            species = record.get("species", [])
            if species:
                species_names = [s.get("name", "") for s in species if isinstance(s, dict) and s.get("name")]
                if species_names:
                    lines.append(f"**Species:** {', '.join(species_names[:10])}")

            lines.append(f"\n*Full record has {len(record)} top-level fields. Use response_format='json' for complete data.*")
            return "\n".join(lines)

        except Exception as e:
            return handle_api_error(e)

    # ---------------------------------------------------------------------------
    # Aggregation fields used by niaid_data_summarize, in display order.
    # Each entry: (api_field, display_label, refinement_filter_syntax)
    # ---------------------------------------------------------------------------
    _SUMMARY_AGG_FIELDS: list[tuple[str, str, str]] = [
        ("@type",                     "Resource type",            "@type:{value}"),
        ("conditionsOfAccess",        "Access conditions",        "conditionsOfAccess:{value}"),
        ("collectionType",            "Collection type",          "collectionType:{value}"),
        ("healthCondition.name",      "Health condition",         "healthCondition.name:{value}"),
        ("infectiousAgent.name",      "Infectious agent",         "infectiousAgent.name:{value}"),
        ("species.name",              "Species",                  "species.name:{value}"),
        ("measurementTechnique.name", "Measurement technique",    "measurementTechnique.name:{value}"),
        ("topicCategory.name",        "Topic category",           "topicCategory.name:{value}"),
        ("funding.funder.name",       "Funder",                   "funding.funder.name:{value}"),
    ]

    @mcp.tool(
        name="niaid_data_summarize",
        annotations={
            "title": "Summarize NIAID Data Search Results",
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": True,
        },
    )
    async def niaid_data_summarize(params: SummarizeInput) -> str:
        """Summarize a NIAID Data search without returning all records to the context.

        Use this tool BEFORE niaid_data_query when a search may return many results,
        or when you need to understand what's available before fetching full records.
        Returns a compact overview: total count, distribution breakdowns across key
        fields, a small sample of top hits, and specific suggestions for narrowing
        the search.

        This is the right tool when:
        - You don't know how many results a query will return
        - The user asks "what's available about X" or "give me an overview of X"
        - A previous niaid_data_query returned 1000+ hits
        - You need to help the user decide how to filter or focus their search

        Args:
            params (SummarizeInput): Validated input parameters containing:
                - q (str): Elasticsearch query string (same syntax as niaid_data_query).
                  Use '*' to summarize the entire catalog. Default: '*'.
                - sample_size (Optional[int]): Top-scoring records to show as examples
                  (1–20). Does NOT return all results. Default: 5.

        Returns:
            str: Markdown summary containing:

            **Overview**
            - Total matching records and query time

            **Distribution** (fields with data only)
            - Resource type breakdown (Dataset, ComputationalTool, ResourceCatalog, …)
            - Access conditions (Open, Restricted, Closed)
            - Health conditions, infectious agents, species, measurement techniques,
              topic categories, funders — wherever data exists for this query

            **Sample records** (top `sample_size` hits by relevance)
            - Name, type, ID, and description snippet for each

            **Refinement suggestions**
            Generated from the actual distribution data:
            - Concrete filter additions (e.g., `AND @type:Dataset`)
            - Field-specific search tips
            - Pagination guidance if proceeding with niaid_data_query

        Examples:
            - Use when: "What COVID-19 resources are available?"
              -> params with q='COVID-19'
            - Use when: A query just returned 48,000 results
              -> params with q=<same query> to understand how to narrow it
            - Use when: "Give me an overview of malaria datasets"
              -> params with q='malaria'
            - Don't use when: You need specific records (use niaid_data_query instead)
            - Don't use when: You have a specific ID (use niaid_data_get instead)
        """
        try:
            agg_fields = ",".join(f for f, _, _ in _SUMMARY_AGG_FIELDS)
            data = await make_api_request(
                "query",
                params={
                    "q": params.q,
                    "size": params.sample_size,
                    "aggs": agg_fields,
                    "facet_size": 8,
                },
            )

            total: int = data.get("total", 0)
            took_ms: int = data.get("took", 0)
            hits: list[dict[str, Any]] = data.get("hits", [])
            facets: dict[str, Any] = data.get("facets", {})

            lines: list[str] = [
                f"# Search Summary: `{params.q}`\n",
                f"**{total:,} total results** ({took_ms} ms)\n",
            ]

            # --- Distribution breakdowns ---
            distribution_lines: list[str] = []
            refinement_suggestions: list[str] = []

            for api_field, label, filter_syntax in _SUMMARY_AGG_FIELDS:
                facet = facets.get(api_field, {})
                terms = parse_facet_terms(facet)
                if not terms:
                    continue

                distribution_lines.append(f"\n**{label}**")
                facet_total = facet.get("total", sum(c for _, c in terms))
                for term, count in terms:
                    pct = (count / facet_total * 100) if facet_total else 0
                    distribution_lines.append(f"- {term}: {count:,} ({pct:.0f}%)")

                # Generate a refinement suggestion for the top term
                top_term, top_count = terms[0]
                filter_clause = filter_syntax.format(value=top_term)
                if len(terms) > 1:
                    refinement_suggestions.append(
                        f'- Filter by {label.lower()}: add `AND {filter_clause}` '
                        f"({top_count:,} results)"
                    )

            if distribution_lines:
                lines.append("## Distribution\n")
                lines.extend(distribution_lines)
                lines.append("")

            # --- Sample hits ---
            if hits:
                lines.append(f"\n## Sample Results (top {len(hits)} of {total:,})\n")
                for hit in hits:
                    name = (
                        hit.get("name") or hit.get("title")
                        or hit.get("alternateName") or hit.get("_id", "Untitled")
                    )
                    rtype = hit.get("@type", "")
                    rid = hit.get("_id", "")
                    desc = hit.get("description") or hit.get("abstract") or ""
                    if len(desc) > 150:
                        desc = desc[:150].rstrip() + "…"
                    lines.append(f"- **{name}** ({rtype}) — ID: `{rid}`")
                    if desc:
                        lines.append(f"  _{desc}_")
                lines.append("")

            # --- Refinement guidance ---
            lines.append("## How to Refine or Use These Results\n")

            if total <= 100:
                lines.append(
                    f"**{total:,} results is manageable.** "
                    "Use `niaid_data_query` with the same `q` to retrieve records. "
                    "Set `size` up to 100 and use `offset` to page through them."
                )
            elif total <= 1000:
                lines.append(
                    f"**{total:,} results — consider filtering.** "
                    "You can retrieve these with `niaid_data_query` using pagination, "
                    "or narrow the search using the filters below."
                )
            else:
                lines.append(
                    f"**{total:,} results is too large to retrieve directly.** "
                    "Use the filters below to narrow to a manageable set, "
                    "then call `niaid_data_query`."
                )

            if refinement_suggestions:
                lines.append("\n**Suggested filters** (append to your query `q`):")
                lines.extend(refinement_suggestions)

            lines.append("\n**Other search tips:**")
            lines.append("- Narrow by field: `name:term`, `description:term`, `abstract:term`")
            lines.append("- Combine filters: `AND field:value AND field2:value2`")
            lines.append("- Exclude terms: `NOT field:value`")
            lines.append("- Date range: `date:[2020-01-01 TO 2023-12-31]`")
            lines.append(
                "- To retrieve records: call `niaid_data_query` with the refined `q`, "
                "`size=20`, and `offset=0`"
            )
            lines.append(
                "- To get full details for a record: call `niaid_data_get` with its `_id`"
            )

            return "\n".join(lines)

        except Exception as e:
            return handle_api_error(e)
