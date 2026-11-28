#!/usr/bin/env python3
"""evidence-gate CLI：把一条 JSON 主张过闸锚定，或核验一条主张。

用法：
  锚定:  python tools/evidence.py anchor --id EV-1 --kind claim --payload '{"k":1}'
  核验:  python tools/evidence.py verify --id EV-1 --kind claim --payload '{"k":1}'
  链校验: python tools/evidence.py chaincheck

演示账本随进程存活，仅作闭环演示；生产使用请接入持久化。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from evidence_gate import EvidenceGate, EmptyPayloadError, DuplicateEvidenceError  # noqa: E402

# 演示用共享账本（进程内）
_GATE = EvidenceGate()
# 预置两条演示证据，便于 verify 演示
_GATE.admit("EV-DEMO-1", "claim", {"statement": "演示主张一", "ok": True})
_GATE.admit("EV-DEMO-2", "report", {"path": "reports/demo.md", "lines": 12})


def main() -> int:
    parser = argparse.ArgumentParser(description="evidence-gate CLI")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_anchor = sub.add_parser("anchor", help="锚定一条证据")
    p_anchor.add_argument("--id", required=True)
    p_anchor.add_argument("--kind", default="claim")
    p_anchor.add_argument("--payload", required=True, help="JSON 字符串")

    p_verify = sub.add_parser("verify", help="核验一条证据")
    p_verify.add_argument("--id", required=True)
    p_verify.add_argument("--kind", default="claim")
    p_verify.add_argument("--payload", required=True, help="JSON 字符串")

    sub.add_parser("chaincheck", help="全链校验")

    args = parser.parse_args()

    if args.cmd == "chaincheck":
        report = _GATE.ledger.verify_chain()
        print(json.dumps({"chain_ok": report.chain_ok, "length": report.length, "detail": report.detail}, ensure_ascii=False))
        return 0 if report.chain_ok else 1

    try:
        payload = json.loads(args.payload)
    except json.JSONDecodeError as exc:
        print(json.dumps({"error": f"payload 不是合法 JSON: {exc}"}, ensure_ascii=False))
        return 2

    if args.cmd == "anchor":
        try:
            anchor = _GATE.admit(args.id, args.kind, payload)
        except (EmptyPayloadError, DuplicateEvidenceError) as exc:
            print(json.dumps({"approved": False, "error": str(exc)}, ensure_ascii=False))
            return 1
        print(json.dumps({"approved": True, "seq": anchor.seq, "digest": anchor.digest, "chain_hash": anchor.chain_hash}, ensure_ascii=False))
        return 0

    report = _GATE.verify(args.id, args.kind, payload)
    print(json.dumps({"anchored": report.anchored, "chain_ok": report.chain_ok, "detail": report.detail}, ensure_ascii=False))
    return 0 if report.anchored else 1


if __name__ == "__main__":
    sys.exit(main())
