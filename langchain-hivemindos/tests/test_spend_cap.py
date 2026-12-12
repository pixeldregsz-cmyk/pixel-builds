"""Offline unit tests: no network, no real key. Run: python -m pytest tests/
or plain: PYTHONPATH=src python -m unittest discover tests -v
"""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from langchain_hivemindos import (  # noqa: E402
    APP_HEADER_VALUE,
    BlockedOperation,
    HivemindOSClient,
    MissingApiKey,
    SpendCapExceeded,
    get_hivemindos_tools,
)
from langchain_hivemindos.client import spend_cap_from_env  # noqa: E402


def fake_transport(calls):
    def transport(method, url, headers, body):
        calls.append((method, url, headers, body))
        return 200, {"ok": True, "result": "stub"}
    return transport


def make_client(calls, cap=100):
    return HivemindOSClient(
        api_key="test-key-not-real",
        max_spend_credits=cap,
        transport=fake_transport(calls),
        env={},
    )


class TestSpendCap(unittest.TestCase):
    def test_default_cap_is_zero_paid_calls_blocked(self):
        self.assertEqual(spend_cap_from_env({}), 0)
        calls = []
        client = make_client(calls, cap=0)
        with self.assertRaises(SpendCapExceeded):
            client.invoke("hive-research", "analyses.create", {},
                          estimated_cost_credits=1)
        self.assertEqual(calls, [])  # refused before any network call

    def test_call_within_cap_goes_through_and_reserves(self):
        calls = []
        client = make_client(calls, cap=100)
        out = client.invoke("hive-research", "analyses.create",
                            {"question": "hi"}, estimated_cost_credits=40)
        self.assertTrue(out["ok"])
        self.assertEqual(client.ledger.spent_credits, 40)
        self.assertEqual(client.ledger.remaining_credits, 60)

    def test_cumulative_calls_cannot_exceed_cap(self):
        calls = []
        client = make_client(calls, cap=100)
        client.invoke("hive-research", "analyses.create", {},
                      estimated_cost_credits=70)
        with self.assertRaises(SpendCapExceeded):
            client.invoke("hive-research", "analyses.create", {},
                          estimated_cost_credits=31)
        self.assertEqual(len(calls), 1)  # second call never sent

    def test_negative_or_missing_estimate_rejected(self):
        client = make_client([], cap=100)
        with self.assertRaises(ValueError):
            client.invoke("hive-research", "analyses.create", {},
                          estimated_cost_credits=-5)

    def test_bad_env_cap_rejected(self):
        with self.assertRaises(ValueError):
            spend_cap_from_env({"HIVEMINDOS_MAX_SPEND_CREDITS": "lots"})
        with self.assertRaises(ValueError):
            spend_cap_from_env({"HIVEMINDOS_MAX_SPEND_CREDITS": "-1"})


class TestHeadersAndKey(unittest.TestCase):
    def test_app_header_and_bearer_on_every_call(self):
        calls = []
        client = make_client(calls)
        client.list_capabilities("hive-research")
        client.invoke("hive-research", "analyses.create", {},
                      estimated_cost_credits=1)
        self.assertEqual(len(calls), 2)
        for method, url, headers, body in calls:
            self.assertEqual(headers["x-hivemindos-app"], APP_HEADER_VALUE)
            self.assertEqual(headers["Authorization"], "Bearer test-key-not-real")
        # mutation carries an idempotency key; read does not need one
        self.assertIn("Idempotency-Key", calls[1][2])

    def test_invoke_url_and_body_shape(self):
        calls = []
        client = make_client(calls)
        client.invoke("hive-research", "analyses.create", {"q": 1},
                      estimated_cost_credits=1)
        method, url, headers, body = calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(url, "https://api.hivemindos.app/v1/services/hive-research/invoke")
        self.assertEqual(json.loads(body),
                         {"operationId": "analyses.create", "input": {"q": 1}, "maxCredits": 1})

    def test_missing_key_raises(self):
        with self.assertRaises(MissingApiKey):
            HivemindOSClient(env={})

    def test_key_from_env_only(self):
        client = HivemindOSClient(env={"HIVEMINDOS_API_KEY": "env-key",
                                       "HIVEMINDOS_MAX_SPEND_CREDITS": "5"})
        self.assertEqual(client.build_headers()["Authorization"], "Bearer env-key")
        self.assertEqual(client.ledger.cap_credits, 5)


class TestBlockedOperations(unittest.TestCase):
    def test_wallet_trading_swap_topup_refused_pre_network(self):
        for service, op in [
            ("managed-wallets", "wallets.create"),
            ("trading", "trades.execute"),
            ("swaps", "swap.execute"),
            ("credits", "credits.x402.top-up"),
            ("hive-research", "wallet.transfer"),
        ]:
            calls = []
            client = make_client(calls, cap=10_000)
            with self.assertRaises(BlockedOperation, msg=f"{service}/{op}"):
                client.invoke(service, op, {}, estimated_cost_credits=1)
            self.assertEqual(calls, [])


class TestTools(unittest.TestCase):
    def test_tools_share_capped_client(self):
        calls = []
        client = make_client(calls, cap=10)
        tools = get_hivemindos_tools(client)
        self.assertEqual([t.name for t in tools],
                         ["hivemindos_invoke", "hivemindos_capabilities"])
        invoke = tools[0]
        run = getattr(invoke, "run", None) or invoke._run
        with self.assertRaises(SpendCapExceeded):
            run(service_id="hive-research", operation_id="analyses.create",
                input_json="{}", estimated_cost_credits=11)
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
