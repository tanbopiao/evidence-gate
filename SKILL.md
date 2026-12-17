---
name: evidence-gate
description: 结论挂接可核验证据：输出溯源、证据链留存
---

# 证据闸门

当需要结论挂接可核验证据相关能力时使用（智能体治理、智能体安全、权限管控、证据链）。

## 用法

```bash
pip install evidence-gate
# 见 README 快速开始
```

```python
from evidence_gate import EvidenceGate

gate = EvidenceGate()
gate.admit("EV-001", "claim", {"statement": "预算已审", "amount": 3})

gate.verify("EV-001", "claim", {"statement": "预算已审", "amount": 3}).anchored  # True
gate.verify("EV-001", "claim", {"statement": "预算已审", "amount": 4}).anchored  # False（篡改检出）
gate.ledger.verify_chain().chain_ok                                              # True
```

详细接入手册见 `docs/agent-setup.md`。
