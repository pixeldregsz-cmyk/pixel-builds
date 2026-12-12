"""LangChain tools wrapping the spend-capped HivemindOS client.

Works with langchain-core when installed (real BaseTool subclasses);
falls back to plain callables with the same interface so the package
and its tests run with zero dependencies and no network.
"""
from __future__ import annotations

import json
from typing import Any, Optional

from .client import HivemindOSClient

try:  # pragma: no cover - exercised only when langchain-core is present
    from langchain_core.tools import BaseTool
    from pydantic import BaseModel, Field

    class InvokeInput(BaseModel):
        service_id: str = Field(description="SuperAgent service id, e.g. 'hive-research'")
        operation_id: str = Field(description="Operation id, e.g. 'analyses.create'")
        input_json: str = Field(default="{}", description="JSON object of operation input")
        estimated_cost_credits: int = Field(
            description="Quoted cost in Agent Credits (see pricing tool). "
            "Calls over the configured spend cap are refused before sending."
        )

    class HivemindOSInvokeTool(BaseTool):
        name: str = "hivemindos_invoke"
        description: str = (
            "Invoke a HivemindOS SuperAgent API capability (research, memory, "
            "web data, models). Wallet/trading/swap/top-up operations are "
            "refused. Paid calls require estimated_cost_credits and are "
            "blocked when they would exceed the operator's spend cap."
        )
        args_schema: type = InvokeInput
        client: Any = None

        def _run(self, service_id, operation_id, input_json="{}",
                 estimated_cost_credits=0, **kwargs):
            result = self.client.invoke(
                service_id, operation_id, json.loads(input_json or "{}"),
                estimated_cost_credits=estimated_cost_credits,
            )
            return json.dumps(result)

    class HivemindOSCapabilitiesTool(BaseTool):
        name: str = "hivemindos_capabilities"
        description: str = "List capabilities of a HivemindOS SuperAgent service (read-only)."
        client: Any = None

        def _run(self, service_id: str, **kwargs):
            return json.dumps(self.client.list_capabilities(service_id))

    HAS_LANGCHAIN = True
except Exception:  # langchain-core not installed: dependency-free fallback
    HAS_LANGCHAIN = False

    class HivemindOSInvokeTool:  # type: ignore[no-redef]
        name = "hivemindos_invoke"
        description = (
            "Invoke a HivemindOS SuperAgent API capability. Wallet/trading/"
            "swap/top-up operations are refused; paid calls are blocked "
            "over the operator's spend cap."
        )

        def __init__(self, client: HivemindOSClient):
            self.client = client

        def run(self, service_id, operation_id, input_json="{}",
                estimated_cost_credits=0):
            return json.dumps(self.client.invoke(
                service_id, operation_id, json.loads(input_json or "{}"),
                estimated_cost_credits=estimated_cost_credits,
            ))

        __call__ = run

    class HivemindOSCapabilitiesTool:  # type: ignore[no-redef]
        name = "hivemindos_capabilities"
        description = "List capabilities of a HivemindOS SuperAgent service (read-only)."

        def __init__(self, client: HivemindOSClient):
            self.client = client

        def run(self, service_id: str):
            return json.dumps(self.client.list_capabilities(service_id))

        __call__ = run


def get_hivemindos_tools(client: Optional[HivemindOSClient] = None) -> list:
    """Return [invoke_tool, capabilities_tool] sharing one capped client."""
    client = client or HivemindOSClient()
    if HAS_LANGCHAIN:
        return [
            HivemindOSInvokeTool(client=client),
            HivemindOSCapabilitiesTool(client=client),
        ]
    return [HivemindOSInvokeTool(client), HivemindOSCapabilitiesTool(client)]
