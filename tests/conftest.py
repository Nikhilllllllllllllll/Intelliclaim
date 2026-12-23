"""Pytest session cleanup hooks to remove synthetic USR-PYTEST-* test accounts."""

from tests._test_auth_helper import cleanup_pytest_users


def pytest_sessionfinish(session, exitstatus):
    cleanup_pytest_users()
