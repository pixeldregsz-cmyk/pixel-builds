# langchain-hivemindos

A LangChain tool for the [HivemindOS SuperAgent API](https://www.hivemindos.app/superagent-api/docs/)
— research, memory, web data, and models behind one API key — with a
**hard spend cap enforced in code**, not just documented.

Built for the SuperAgent API integration bounty ("LangChain tool",
25,000 credits): https://www.hivemindos.app/superagent-api/rewards/

## Safety first (the whole point)

- **Spend cap, default zero.** Paid calls are refused *before any network
  traffic* unless the operator sets `HIVEMINDOS_MAX_SPEND_CREDITS` to a
  whole number of Agent Credits. Every paid call must declare its
  estimated cost (check pricing first); cumulative estimates can never
  exceed the cap in a process. There is no silent spending.
- **No money-moving operations, ever.** Wallet, trading, swap, transfer,
  signing, x402, and credit top-up services/operations are refused in
  code, before sending.
- **Key from the environment only.** `HIVEMINDOS_API_KEY` is read from
  the environment, never hardcoded, never logged, never put in errors.
  Use a restricted key (e.g. `services:read` + `services:invoke` scoped
  to the services you need) and keep it server-side.
- **App attribution on every call.** Every request sends
  `x-hivemindos-app: app_7d7e5aafd321`, so usage through this tool is
  attributed to the app (the app earns 5% of what others spend through
  it, per the rewards page; your own use doesn't count).
- **Idempotency.** Mutations send a unique `Idempotency-Key`, so a retry
  returns the first result instead of repeating paid work.

## Install

```bash
pip install langchain-hivemindos            # once published
pip install "langchain-hivemindos[langchain]"  # with langchain-core
# from source:
pip install .
```

Zero required dependencies: the client uses only the Python standard
library. If `langchain-core` is installed, the tools are real LangChain
`BaseTool`s; otherwise they are plain callables with the same interface.

## Usage

```bash
export HIVEMINDOS_API_KEY="hmos_live_..."      # your key, server-side only
export HIVEMINDOS_MAX_SPEND_CREDITS="100"      # hard cap; omit/0 = no paid calls
```

```python
from langchain_hivemindos import get_hivemindos_tools

tools = get_hivemindos_tools()   # [hivemindos_invoke, hivemindos_capabilities]
# Hand `tools` to your LangChain agent as usual.
```

Direct client use:

```python
from langchain_hivemindos import HivemindOSClient

client = HivemindOSClient()  # key + cap from environment
print(client.pricing())                       # read-only
print(client.list_capabilities("hive-research"))  # read-only
result = client.invoke(
    "hive-research", "analyses.create",
    {"question": "Summarize the strongest evidence for this thesis."},
    estimated_cost_credits=12,   # quoted cost; refused if over cap
)
```

API base: `https://api.hivemindos.app/v1`. Invoke route:
`POST /services/{serviceId}/invoke` with `{"operationId": ..., "input": {...}}`.
The OpenAPI contract at `https://api.hivemindos.app/v1/openapi.json` is
authoritative for request/response schemas — verify against it before
relying on a new operation.

## Tests

Offline, no network, no real key:

```bash
PYTHONPATH=src python -m unittest discover tests -v
# or: pip install -e ".[dev]" && pytest
```

Tests cover: default-zero cap blocking paid calls pre-network, cumulative
cap enforcement, app header + bearer + idempotency header on every call,
env-only key handling, and wallet/trading/swap/top-up refusal.

## License

MIT. See [LICENSE](LICENSE).
