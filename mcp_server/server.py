"""证据闸门 MCP 服务器（stdio）：锚定账本内核的 MCP 工具面。

工具面八件：
  admit         过闸锚定：校验后写入哈希链账本，重复锚定即拒
  verify        对外核验：链完整性 + 证据在册性一并出具
  verify_chain  链校验：按序重放全链，含序号连续性与链哈希续接
  get           查账：按证据 ID 取锚定记录
  records       账本：按 seq 返回全部锚定记录（只读快照）
  head          链头：当前链头哈希
  to_json       快照：账本全量 JSON（供导出与跨端核对）
  selftest      自测：锚定→核验→篡改检出→链校验→重复拒绝

状态：进程内持有账本正本（单服务器持有，勿并行手改）；
账本随进程累积，进程退出即散——内核无持久化契约，门面如实继承。
依赖：mcp>=1.0（仅本门面需要，内核保持纯标准库）。
"""
import os
import sys
from dataclasses import asdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

from mcp.server.fastmcp import FastMCP

from evidence_gate import (
    DuplicateEvidenceError,
    EvidenceGate,
    EvidenceGateError,
)

mcp = FastMCP("evidence-gate")

_gate = EvidenceGate()


def _report(report) -> dict:
    """VerificationReport → 纯 dict（dataclass 不可直接序列化）。"""
    return asdict(report)


def _anchor(anchor) -> dict:
    return {
        "seq": anchor.seq,
        "evidence_id": anchor.evidence_id,
        "kind": anchor.kind,
        "digest": anchor.digest,
        "payload_digest": anchor.payload_digest,
        "prev": anchor.prev,
        "chain_hash": anchor.chain_hash,
    }


@mcp.tool()
def admit(evidence_id: str, kind: str, payload) -> dict:
    """证据过闸：载荷为空不予过闸；同一 evidence_id 重复锚定即拒。"""
    return _anchor(_gate.admit(evidence_id, kind, payload))


@mcp.tool()
def verify(evidence_id: str, kind: str, payload) -> dict:
    """对外核验：返回链完整性与该证据在册性（在册且载荷一致 / 不在册或载荷被篡改）。"""
    return _report(_gate.verify(evidence_id, kind, payload))


@mcp.tool()
def verify_chain() -> dict:
    """链校验：按序重放全链，序号不连续或链哈希不续即报断裂位置。"""
    return _report(_gate.ledger.verify_chain())


@mcp.tool()
def get(evidence_id: str):
    """查账：按证据 ID 取锚定记录；未锚定返回 null。"""
    record = _gate.ledger.get(evidence_id)
    return _anchor(record) if record else None


@mcp.tool()
def records() -> list:
    """账本：按 seq 返回全部锚定记录（只读快照）。"""
    return [_anchor(r) for r in _gate.ledger.records()]


@mcp.tool()
def head() -> str:
    """链头：当前链头哈希；空账本返回创世 prev（64 个 0）。"""
    return _gate.ledger.head


@mcp.tool()
def to_json() -> str:
    """快照：账本全量 JSON 字符串（版本/链头/全部记录），供导出与跨端核对。"""
    return _gate.ledger.to_json()


@mcp.tool()
def selftest() -> bool:
    """自测：内嵌闭环（锚定→核验→篡改检出→链校验→重复拒绝），返回是否全过。"""
    return _gate.selftest()


def main():
    mcp.run()


if __name__ == "__main__":
    main()
