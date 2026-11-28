"""三步最小闭环：过闸 → 核验 → 链校验。"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evidence_gate import EvidenceGate, demo  # noqa: E402

if __name__ == "__main__":
    print(demo())

    gate = EvidenceGate()
    gate.admit("EV-001", "claim", {"statement": "样例主张", "value": 1})
    print("在册核验:", gate.verify("EV-001", "claim", {"statement": "样例主张", "value": 1}).anchored)
    print("篡改核验:", gate.verify("EV-001", "claim", {"statement": "样例主张", "value": 2}).anchored)
    print("链校验:", gate.ledger.verify_chain().chain_ok)
