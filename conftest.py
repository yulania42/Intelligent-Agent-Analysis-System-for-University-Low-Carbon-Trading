"""Root conftest.py — sets required env vars before any module is imported.

This allows tests to import agent/config modules without a real .env file.
Individual test fixtures can patch specific settings values as needed.
"""

import os

# Must be set before config.settings is imported (module-level Settings() call)
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-placeholder")
