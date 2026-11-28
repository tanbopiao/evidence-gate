"""证据闸门 · MCP 门面回归（过闸/核验/链校验/查账/快照经门面走通）

门面工具经 @mcp.tool() 装饰仍可直接调用（FastMCP 返回原函数）。
mcp SDK 缺失时整组跳过，内核测试保持 mcp 无关。
"""

import unittest

try:
    import mcp  # noqa: F401
    HAS_MCP = True
except ImportError:
    HAS_MCP = False


@unittest.skipUnless(HAS_MCP, "mcp SDK 不可用，跳过门面回归")
class McpFacadeDomain(unittest.TestCase):
    """门面域：经 MCP 工具面走通过闸、核验、篡改检出、链校验、重复拒绝。"""

    def setUp(self):
        import mcp_server.server as srv
        srv._gate = srv.EvidenceGate()
        self.srv = srv

    def test_admit_and_verify(self):
        r = self.srv.admit(evidence_id="EV-1", kind="claim", payload={"amount": 3})
        self.assertEqual(r["seq"], 1)
        report = self.srv.verify(evidence_id="EV-1", kind="claim", payload={"amount": 3})
        self.assertTrue(report["chain_ok"])
        self.assertTrue(report["anchored"])

    def test_tamper_detected_via_facade(self):
        self.srv.admit(evidence_id="EV-1", kind="claim", payload={"amount": 3})
        report = self.srv.verify(evidence_id="EV-1", kind="claim", payload={"amount": 4})
        self.assertFalse(report["anchored"])

    def test_verify_chain_and_head(self):
        self.srv.admit(evidence_id="A", kind="claim", payload={"a": 1})
        self.srv.admit(evidence_id="B", kind="report", payload={"b": 2})
        report = self.srv.verify_chain()
        self.assertTrue(report["chain_ok"])
        self.assertEqual(report["length"], 2)
        self.assertEqual(len(self.srv.head()), 64)

    def test_get_records_snapshot(self):
        self.srv.admit(evidence_id="A", kind="claim", payload={"a": 1})
        self.assertIsNotNone(self.srv.get(evidence_id="A"))
        self.assertIsNone(self.srv.get(evidence_id="X"))
        self.assertEqual(len(self.srv.records()), 1)
        snapshot = self.srv.to_json()
        self.assertIn('"head"', snapshot)

    def test_duplicate_and_empty_rejected(self):
        self.srv.admit(evidence_id="A", kind="claim", payload={"a": 1})
        with self.assertRaises(self.srv.DuplicateEvidenceError):
            self.srv.admit(evidence_id="A", kind="claim", payload={"a": 1})
        with self.assertRaises(self.srv.EvidenceGateError):
            self.srv.admit(evidence_id="B", kind="claim", payload={})

    def test_selftest(self):
        self.assertTrue(self.srv.selftest())


if __name__ == "__main__":
    unittest.main()
