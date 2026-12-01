"""Keep integration fixtures under tests.integration during pytest collection.

When pytest imports conftest from this package, it adds the repository root to
the import path. Adding this directory would expose its agent_tools tests as a
top-level package and shadow the editable Agent Tools installation.
"""
