"""Pydantic models for NIAID Data MCP server input validation."""

from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field


class ResponseFormat(str, Enum):
    """Output format for tool responses."""

    MARKDOWN = "markdown"
    JSON = "json"


class GetInput(BaseModel):
    """Input model for fetching a single NIAID Data record by ID."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )

    id: str = Field(
        description=(
            "The unique record identifier (e.g., 'dde_373d5e89c734f65e'). "
            "IDs are returned in the '_id' field of niaid_data_query results."
        ),
        min_length=1,
        max_length=200,
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.JSON,
        description=(
            "Output format: 'json' (default) returns the complete raw record; "
            "'markdown' returns a human-readable summary."
        ),
    )


class SummarizeInput(BaseModel):
    """Input model for summarizing a potentially large set of NIAID Data results."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )

    q: str = Field(
        default="*",
        description=(
            "Elasticsearch query string to summarize. Use '*' for the entire catalog. "
            "Same syntax as niaid_data_query — supports field-specific queries, "
            "boolean operators, and wildcards."
        ),
        max_length=2000,
    )
    sample_size: Optional[int] = Field(
        default=5,
        description=(
            "Number of top-scoring records to include as examples in the summary (1–20). "
            "These illustrate what the results look like without flooding the context. Default: 5."
        ),
        ge=1,
        le=20,
    )


class QueryInput(BaseModel):
    """Input model for the NIAID Data query operation."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        validate_assignment=True,
        extra="forbid",
    )

    q: str = Field(
        default="*",
        description=(
            "Elasticsearch query string. Use '*' for all records. "
            "Supports field-specific queries like 'name:COVID' or 'author.name:Smith'. "
            "Supports boolean operators AND, OR, NOT and wildcards (e.g., 'infect*'). "
            "Example: 'COVID-19 AND @type:Dataset'"
        ),
        max_length=2000,
    )
    size: Optional[int] = Field(
        default=10,
        description="Number of results to return (1-1000). Default: 10.",
        ge=1,
        le=1000,
    )
    offset: Optional[int] = Field(
        default=0,
        description=(
            "Number of results to skip for pagination. "
            "Use with 'size' to page through results (e.g., offset=10, size=10 for page 2)."
        ),
        ge=0,
    )
    sort: Optional[str] = Field(
        default=None,
        description=(
            "Field to sort results by. Prefix with '-' for descending order "
            "(e.g., '-date' for newest first). Default: relevance score."
        ),
    )
    fields: Optional[str] = Field(
        default=None,
        description=(
            "Comma-separated list of fields to include in each result "
            "(e.g., 'name,description,date,@type'). Returns all fields if omitted."
        ),
    )
    aggs: Optional[List[str]] = Field(
        default=None,
        description=(
            "Fields to aggregate (facet) by. Returns term counts for each field. "
            "Example: ['@type', 'conditionsOfAccess', 'species.name']"
        ),
    )
    facet_size: Optional[int] = Field(
        default=10,
        description="Maximum number of values to return per aggregation bucket. Default: 10.",
        ge=1,
        le=1000,
    )
    explain: Optional[bool] = Field(
        default=None,
        description="If true, include relevance score explanation for each result.",
    )
    response_format: ResponseFormat = Field(
        default=ResponseFormat.MARKDOWN,
        description=(
            "Output format: 'markdown' for human-readable summary "
            "or 'json' for complete machine-readable data."
        ),
    )
