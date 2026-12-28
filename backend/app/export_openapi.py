"""Print the OpenAPI schema (used to generate the frontend's TypeScript types)."""

from __future__ import annotations

import json

from app.core.config import Settings
from app.main import create_app

if __name__ == "__main__":
    schema = create_app(settings=Settings(database_url="postgresql+psycopg://unused")).openapi()
    print(json.dumps(schema, indent=2, sort_keys=True))
