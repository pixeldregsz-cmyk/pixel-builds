"""LangChain tool for the HivemindOS SuperAgent API, with a hard spend cap."""
from .client import (
    APP_HEADER_NAME,
    APP_HEADER_VALUE,
    BlockedOperation,
    HivemindOSClient,
    MissingApiKey,
    SpendCapExceeded,
    SpendLedger,
)
from .tools import (
    HivemindOSCapabilitiesTool,
    HivemindOSInvokeTool,
    get_hivemindos_tools,
)

__version__ = "0.1.0"
__all__ = [
    "APP_HEADER_NAME", "APP_HEADER_VALUE", "BlockedOperation",
    "HivemindOSClient", "HivemindOSCapabilitiesTool", "HivemindOSInvokeTool",
    "MissingApiKey", "SpendCapExceeded", "SpendLedger",
    "get_hivemindos_tools", "__version__",
]
