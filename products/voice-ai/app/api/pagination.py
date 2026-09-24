"""Shared, bounded pagination parameters.

BUG-013: `skip` / `limit` were bare ints, so `limit=-5`, `skip=-1` or a value
beyond MySQL's range reached the SQL as LIMIT/OFFSET and came back as HTTP 500
(and `limit=1000000` was accepted, letting one request pull a whole table).
Out-of-range values are now rejected with 422 before any query runs.

Annotated (rather than `= Query(...)`) keeps the plain-int defaults, so code and
tests that call the endpoint functions directly are unaffected.
"""

from typing import Annotated

from fastapi import Query

MAX_PAGE_SIZE = 500
MAX_SKIP = 1_000_000

Skip = Annotated[int, Query(ge=0, le=MAX_SKIP, description="Number of rows to skip")]
Limit = Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE, description=f"Page size (1-{MAX_PAGE_SIZE})")]
