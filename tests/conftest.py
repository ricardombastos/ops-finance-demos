import pytest


@pytest.fixture(autouse=True)
def _neutral_brand():
    """Each test starts from the neutral palette, whatever app an earlier test loaded."""
    from engine import ui
    ui.set_brand({})
    yield
    ui.set_brand({})
