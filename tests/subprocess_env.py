"""Helpers for test subprocesses that must not participate in pytest-cov aggregation."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import TypeAlias

_Environ: TypeAlias = dict[str, str]

_COVERAGE_ENV_PREFIXES = ("COV_CORE", "COVERAGE")


def pytest_cov_injection_present(environ: Mapping[str, str] | None = None) -> bool:
    """Return whether *environ* carries pytest-cov / coverage subprocess injection."""
    source = os.environ if environ is None else environ
    return any(key.startswith(_COVERAGE_ENV_PREFIXES) for key in source)


def env_without_pytest_cov(
    base: Mapping[str, str] | None = None,
    *,
    extra: Mapping[str, str] | None = None,
) -> _Environ:
    """Build a subprocess environment without pytest-cov parallel-coverage variables.

    pytest-cov sets ``COVERAGE_PROCESS_START`` and ``COV_CORE_*`` on the parent
    process. Child interpreters that inherit them write parallel ``.coverage.*``
    databases that may not match the parent's branch-coverage configuration,
    causing ``coverage combine`` to fail at session end.
    """
    env: _Environ = dict(base or os.environ)
    for key in tuple(env):
        if key.startswith(_COVERAGE_ENV_PREFIXES):
            env.pop(key, None)
    if extra:
        env.update(extra)
    return env
