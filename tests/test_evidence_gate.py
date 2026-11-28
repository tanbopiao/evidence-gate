"""evidence-gate 五域回归测试。

域一：证据摘要（Evidence）
域二：锚定账本（AnchorLedger）
域三：证据闸门（EvidenceGate）
域四：核验与防篡改（Verification）
域五：自测与样例（Selftest & Demo）
"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import evidence_gate as eg  # noqa: E402


class TestEvidenceDomain(unittest.TestCase):
    """域一：证据摘要。"""

    def test_digest_deterministic(self):
        a = eg.Evidence("E1", "claim", {"k": 1, "v": "x"})
        b = eg.Evidence("E1", "claim", {"v": "x", "k": 1})
        self.assertEqual(a.digest, b.digest)

    def test_digest_sensitive_to_payload(self):
        a = eg.Evidence("E1", "claim", {"k": 1})
        b = eg.Evidence("E1", "claim", {"k": 2})
        self.assertNotEqual(a.digest, b.digest)

    def test_digest_sensitive_to_id_and_kind(self):
        a = eg.Evidence("E1", "claim", {"k": 1})
        b = eg.Evidence("E2", "claim", {"k": 1})
        c = eg.Evidence("E1", "report", {"k": 1})
        self.assertNotEqual(a.digest, b.digest)
        self.assertNotEqual(a.digest, c.digest)

    def test_empty_id_rejected(self):
        with self.assertRaises(eg.EmptyPayloadError):
            eg.Evidence("", "claim", {"k": 1})

    def test_empty_kind_rejected(self):
        with self.assertRaises(eg.EmptyPayloadError):
            eg.Evidence("E1", "", {"k": 1})


class TestLedgerDomain(unittest.TestCase):
    """域二：锚定账本。"""

    def test_empty_ledger_head_is_genesis(self):
        ledger = eg.AnchorLedger()
        self.assertEqual(ledger.head, "0" * 64)
        self.assertEqual(len(ledger), 0)

    def test_anchor_appends_with_seq(self):
        ledger = eg.AnchorLedger()
        r1 = ledger.anchor(eg.Evidence("E1", "claim", {"a": 1}))
        r2 = ledger.anchor(eg.Evidence("E2", "claim", {"b": 2}))
        self.assertEqual((r1.seq, r2.seq), (1, 2))
        self.assertEqual(len(ledger), 2)

    def test_duplicate_evidence_rejected(self):
        ledger = eg.AnchorLedger()
        ledger.anchor(eg.Evidence("E1", "claim", {"a": 1}))
        with self.assertRaises(eg.DuplicateEvidenceError):
            ledger.anchor(eg.Evidence("E1", "claim", {"a": 1}))

    def test_chain_links_prev(self):
        ledger = eg.AnchorLedger()
        r1 = ledger.anchor(eg.Evidence("E1", "claim", {"a": 1}))
        r2 = ledger.anchor(eg.Evidence("E2", "claim", {"b": 2}))
        self.assertEqual(r1.prev, "0" * 64)
        self.assertEqual(r2.prev, r1.chain_hash)
        self.assertEqual(ledger.head, r2.chain_hash)

    def test_get_returns_record(self):
        ledger = eg.AnchorLedger()
        r = ledger.anchor(eg.Evidence("E1", "claim", {"a": 1}))
        self.assertIs(ledger.get("E1"), r)
        self.assertIsNone(ledger.get("E404"))


class TestGateDomain(unittest.TestCase):
    """域三：证据闸门。"""

    def test_admit_anchors_evidence(self):
        gate = eg.EvidenceGate()
        anchor = gate.admit("E1", "claim", {"ok": True})
        self.assertEqual(anchor.seq, 1)

    def test_admit_rejects_empty_payload(self):
        gate = eg.EvidenceGate()
        for bad in (None, "", {}, []):
            with self.assertRaises(eg.EmptyPayloadError):
                gate.admit("E1", "claim", bad)

    def test_gate_uses_own_ledger(self):
        g1, g2 = eg.EvidenceGate(), eg.EvidenceGate()
        g1.admit("E1", "claim", {"a": 1})
        self.assertIsNone(g2.ledger.get("E1"))


class TestVerificationDomain(unittest.TestCase):
    """域四：核验与防篡改。"""

    def test_chain_verify_passes(self):
        gate = eg.EvidenceGate()
        for i in range(5):
            gate.admit(f"E{i}", "claim", {"i": i})
        report = gate.ledger.verify_chain()
        self.assertTrue(report.chain_ok)
        self.assertEqual(report.length, 5)

    def test_tampered_payload_detected(self):
        gate = eg.EvidenceGate()
        gate.admit("E1", "claim", {"amount": 3})
        report = gate.verify("E1", "claim", {"amount": 4})
        self.assertFalse(report.anchored)

    def test_unknown_evidence_not_anchored(self):
        gate = eg.EvidenceGate()
        gate.admit("E1", "claim", {"a": 1})
        report = gate.verify("E404", "claim", {"a": 1})
        self.assertFalse(report.anchored)

    def test_ledger_snapshot_roundtrip(self):
        gate = eg.EvidenceGate()
        gate.admit("E1", "claim", {"a": 1})
        snapshot = json.loads(gate.ledger.to_json())
        self.assertEqual(snapshot["head"], gate.ledger.head)
        self.assertEqual(len(snapshot["records"]), 1)


class TestSelftestDomain(unittest.TestCase):
    """域五：自测与样例。"""

    def test_embedded_selftest(self):
        self.assertTrue(eg.EvidenceGate().selftest())

    def test_demo_flow(self):
        text = eg.demo()
        self.assertIn("链完整: True", text)
        self.assertIn("在册: True", text)


class TestCompensatingTamperDomain(unittest.TestCase):
    """域六：补偿性篡改检出（串接歧义破口回归）。

    定宽 hex 摘要夹变长字段存在串接歧义：把 seq=1/kind="23x" 改成
    seq=12/kind="3x" 可拼出同一串接串。若链校验不查序号连续性，
    补偿性篡改将逃过重放；修复后必须报断裂。
    """

    def test_seq_continuity_checked(self):
        gate = eg.EvidenceGate()
        gate.admit("E1", "23x", {"a": 1})
        gate.admit("E2", "claim", {"b": 2})
        record = gate.ledger.get("E1")
        object.__setattr__(record, "seq", 12)   # 补偿性篡改：seq 1→12
        object.__setattr__(record, "kind", "3x")  # 变长字段同步补偿
        report = gate.ledger.verify_chain()
        self.assertFalse(report.chain_ok)
        self.assertEqual(report.broken_seq, 12)

    def test_normal_chain_unaffected(self):
        gate = eg.EvidenceGate()
        for i in range(3):
            gate.admit(f"E{i}", "kind-%d" % i, {"i": i})
        self.assertTrue(gate.ledger.verify_chain().chain_ok)


if __name__ == "__main__":
    unittest.main()
