"""
Pagination classes for DCT Data Collection Platform.

StandardResultsSetPagination:
  - Default page size: 50 (matches the design spec for submission lists).
  - Clients can request a different page size via ?page_size=N (max 200).
  - Response envelope includes count, next, previous, and results.
"""

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class StandardResultsSetPagination(PageNumberPagination):
    """Standard paginator used across all list endpoints."""

    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200
    page_query_param = "page"

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "total_pages": self.page.paginator.num_pages,
                "current_page": self.page.number,
                "results": data,
            }
        )

    def get_paginated_response_schema(self, schema):
        return {
            "type": "object",
            "properties": {
                "count": {"type": "integer", "example": 123},
                "next": {"type": "string", "nullable": True, "format": "uri"},
                "previous": {"type": "string", "nullable": True, "format": "uri"},
                "total_pages": {"type": "integer", "example": 3},
                "current_page": {"type": "integer", "example": 1},
                "results": schema,
            },
        }


class LargeResultsSetPagination(PageNumberPagination):
    """Used for endpoints that may return larger datasets (e.g. analytics time-series)."""

    page_size = 100
    page_size_query_param = "page_size"
    max_page_size = 1000
