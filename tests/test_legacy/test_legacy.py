from collections.abc import Callable
from pathlib import Path

from pytest import warns

from cellophane.testing import parametrize_from_yaml

with warns(DeprecationWarning, match="YAML test definitions will be removed"):
    @parametrize_from_yaml([Path(__file__).parent / "test_legacy.yaml"])
    def test_integration(definition: dict, run_definition: Callable) -> None:
        run_definition(definition)
