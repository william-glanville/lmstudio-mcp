import sys
from pathlib import Path

import pytest

tests_directory = str(Path(__file__).resolve().parent)
if tests_directory not in sys.path:
    sys.path.insert(0, tests_directory)

@pytest.fixture(autouse=True)
def offline_network_guard(monkeypatch):
    from offline_network_guard import install_network_guard

    return install_network_guard(monkeypatch)
