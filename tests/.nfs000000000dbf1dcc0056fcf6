# evidence-gate 回归铁律

本文件登记证据闸门的回归契约。任何改动若触碰下列契约，必须先补用例、再改码、全绿后合入。

## 哈希链契约
1. 创世块 prev 恒为 64 个 0；seq 从 1 起连续递增。
2. 链哈希 = SHA256(prev_chain_hash + seq + kind + digest + payload_digest)，输入顺序不得变更。
3. 账本只追加：不提供删除、改写或回滚接口；历史记录一经锚定不可变。
4. 链校验必须按序重放，断裂时报告首个断裂 seq，不静默吞掉。

## 摘要契约
5. 载荷摘要与证据摘要统一 SHA-256，序列化使用确定性 canonical（sort_keys、无空白）。
6. 证据摘要必须对 evidence_id、kind、payload 三者全部敏感。

## 闸门行为契约
7. 空载荷（None/""/{}/[]）不予过闸，抛 EmptyPayloadError。
8. 同一 evidence_id 重复锚定抛 DuplicateEvidenceError，不得覆盖。
9. 核验结论只有两类：在册且载荷一致 / 不在册或载荷被篡改；不设第三态。

## 工程契约
10. 纯标准库，不引入第三方依赖。
11. 内嵌 selftest() 必须覆盖：锚定→核验→篡改检出→重复拒绝→链校验。
