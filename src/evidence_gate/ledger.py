"""evidence-gate 证据闸门：溯源锚定与真值账本内核。

命名即种子：证据闸门——凡过闸必锚定。
- 证据（Evidence）：进入闸门的一条原始主张，含类型、载荷与确定性摘要。
- 锚定（Anchor）：把证据摘要写入锚定账本的追加动作，账本即真值。
- 锚定账本（AnchorLedger）：哈希链追加账本，创世块 prev 为 64 个 0，
  seq 从 1 起；任何回改都会破坏链校验。
- 核验（Verification）：按序重放全链、比对每条记录摘要与链哈希，
  出具「链完整 / 链断裂」与「锚定在册 / 不在册」两类结论。

设计约定：
- 纯标准库，无第三方依赖。
- 摘要统一 SHA-256，链哈希 = SHA256(prev_chain_hash + seq + kind + digest + payload)。
- 账本只追加不删除；核验失败必须显式报告断裂位置，不静默吞掉。
- 链校验含序号连续性：seq 必须等于账位（防串接歧义下的补偿性篡改）。

# 生长记录 2026-11-29：verify_chain 补序号连续性校验（串接歧义补偿篡改破口）；
#                      新增 MCP 门面（mcp_server/），双形态分流随长随开放
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

_VERSION = "0.1.0"
_GENESIS_PREV = "0" * 64


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def canonical(payload: Any) -> str:
    """任意 JSON 兼容载荷的确定性序列化。"""
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


class EvidenceGateError(Exception):
    """证据闸门异常基类。"""


class DuplicateEvidenceError(EvidenceGateError):
    """同一 evidence_id 重复锚定。"""


class EmptyPayloadError(EvidenceGateError):
    """载荷为空或无法序列化。"""


@dataclass(frozen=True)
class Evidence:
    """一条待锚定的证据。"""

    evidence_id: str
    kind: str
    payload: Any

    def __post_init__(self) -> None:
        if not self.evidence_id:
            raise EmptyPayloadError("evidence_id 不能为空")
        if not self.kind:
            raise EmptyPayloadError("kind 不能为空")

    @property
    def digest(self) -> str:
        return _digest(canonical({"id": self.evidence_id, "kind": self.kind, "payload": self.payload}))


@dataclass(frozen=True)
class Anchor:
    """账本中的一条锚定记录。"""

    seq: int
    evidence_id: str
    kind: str
    digest: str
    payload_digest: str
    prev: str
    chain_hash: str


@dataclass
class VerificationReport:
    """核验报告：链完整性 + 指定证据在册性。"""

    chain_ok: bool
    length: int
    broken_seq: Optional[int] = None
    anchored: Optional[bool] = None
    evidence_id: Optional[str] = None
    detail: str = ""


class AnchorLedger:
    """锚定账本：只追加的哈希链真值账本。"""

    def __init__(self) -> None:
        self._records: List[Anchor] = []
        self._prev_chain_hash: str = _GENESIS_PREV
        self._index: Dict[str, Anchor] = {}

    def __len__(self) -> int:
        return len(self._records)

    @property
    def head(self) -> str:
        """当前链头哈希；空账本返回创世 prev。"""
        return self._prev_chain_hash

    def anchor(self, evidence: Evidence) -> Anchor:
        """把一条证据锚定进账本。"""
        if evidence.evidence_id in self._index:
            raise DuplicateEvidenceError(f"证据已锚定: {evidence.evidence_id}")
        payload_digest = _digest(canonical(evidence.payload))
        seq = len(self._records) + 1
        chain_hash = _digest(
            self._prev_chain_hash + str(seq) + evidence.kind + evidence.digest + payload_digest
        )
        record = Anchor(
            seq=seq,
            evidence_id=evidence.evidence_id,
            kind=evidence.kind,
            digest=evidence.digest,
            payload_digest=payload_digest,
            prev=self._prev_chain_hash,
            chain_hash=chain_hash,
        )
        self._records.append(record)
        self._index[evidence.evidence_id] = record
        self._prev_chain_hash = chain_hash
        return record

    def get(self, evidence_id: str) -> Optional[Anchor]:
        """按证据 ID 查锚定记录。"""
        return self._index.get(evidence_id)

    def records(self) -> List[Anchor]:
        """按 seq 返回全部锚定记录（只读快照）。"""
        return list(self._records)

    def verify_chain(self) -> VerificationReport:
        """按序重放全链，校验序号连续、链接续与摘要一致。"""
        prev = _GENESIS_PREV
        for position, record in enumerate(self._records, start=1):
            if record.seq != position:
                return VerificationReport(
                    chain_ok=False,
                    length=len(self._records),
                    broken_seq=record.seq,
                    detail=f"seq={record.seq} 处序号不连续（应为 {position}）",
                )
            expect = _digest(
                prev + str(record.seq) + record.kind + record.digest + record.payload_digest
            )
            if record.prev != prev or record.chain_hash != expect:
                return VerificationReport(
                    chain_ok=False,
                    length=len(self._records),
                    broken_seq=record.seq,
                    detail=f"seq={record.seq} 处链哈希不续",
                )
            prev = record.chain_hash
        return VerificationReport(
            chain_ok=True, length=len(self._records), detail="全链校验通过"
        )

    def verify_evidence(self, evidence: Evidence) -> VerificationReport:
        """核验指定证据是否在册且载荷未被篡改。"""
        chain_report = self.verify_chain()
        record = self._index.get(evidence.evidence_id)
        anchored = (
            record is not None
            and record.digest == evidence.digest
            and record.payload_digest == _digest(canonical(evidence.payload))
        )
        return VerificationReport(
            chain_ok=chain_report.chain_ok,
            length=chain_report.length,
            broken_seq=chain_report.broken_seq,
            anchored=anchored,
            evidence_id=evidence.evidence_id,
            detail="在册且载荷一致" if anchored else "不在册或载荷被篡改",
        )

    def to_json(self) -> str:
        """账本快照（供导出与跨端核对）。"""
        return canonical(
            {
                "version": _VERSION,
                "head": self.head,
                "records": [
                    {
                        "seq": r.seq,
                        "evidence_id": r.evidence_id,
                        "kind": r.kind,
                        "digest": r.digest,
                        "payload_digest": r.payload_digest,
                        "prev": r.prev,
                        "chain_hash": r.chain_hash,
                    }
                    for r in self._records
                ],
            }
        )


class EvidenceGate:
    """证据闸门：锚定入口 + 核验出口。"""

    def __init__(self) -> None:
        self.ledger = AnchorLedger()

    def admit(self, evidence_id: str, kind: str, payload: Any) -> Anchor:
        """证据过闸：校验后锚定入账。"""
        if payload is None or payload == "" or payload == {} or payload == []:
            raise EmptyPayloadError("载荷为空，不予过闸")
        return self.ledger.anchor(Evidence(evidence_id=evidence_id, kind=kind, payload=payload))

    def verify(self, evidence_id: str, kind: str, payload: Any) -> VerificationReport:
        """对外核验：链完整性与证据在册性一并出具。"""
        return self.ledger.verify_evidence(
            Evidence(evidence_id=evidence_id, kind=kind, payload=payload)
        )

    def selftest(self) -> bool:
        """内嵌自测：锚定→核验→篡改检出→链校验。"""
        gate = EvidenceGate()
        gate.admit("EV-1", "claim", {"statement": "预算已审", "amount": 3})
        gate.admit("EV-2", "report", {"path": "reports/a.md", "lines": 42})
        ok = gate.verify("EV-1", "claim", {"statement": "预算已审", "amount": 3}).anchored
        tampered = gate.verify("EV-1", "claim", {"statement": "预算已审", "amount": 4}).anchored
        chain_ok = gate.ledger.verify_chain().chain_ok
        try:
            gate.admit("EV-1", "claim", {"statement": "预算已审", "amount": 3})
            dup_blocked = False
        except DuplicateEvidenceError:
            dup_blocked = True
        return bool(ok and (not tampered) and chain_ok and dup_blocked)


def demo() -> str:
    """三步最小闭环：过闸→核验→链校验。"""
    gate = EvidenceGate()
    gate.admit("EV-DEMO", "claim", {"statement": "样例主张", "ok": True})
    report = gate.verify("EV-DEMO", "claim", {"statement": "样例主张", "ok": True})
    chain = gate.ledger.verify_chain()
    return f"锚定 1 条；在册: {report.anchored}；链完整: {chain.chain_ok}；账本头: {gate.ledger.head[:16]}…"


selftest = EvidenceGate().selftest
