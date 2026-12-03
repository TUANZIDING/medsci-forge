import pytest
from medsci_forge.l1_ledger.storagev1 import Ledger

@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "fixture.sqlite")
