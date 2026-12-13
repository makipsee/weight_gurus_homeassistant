"""Fixtures."""
import pytest


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable loading of custom_components."""
    yield


@pytest.fixture(autouse=True)
def _recorder(recorder_mock):
    """The integration depends on the recorder."""
    yield
