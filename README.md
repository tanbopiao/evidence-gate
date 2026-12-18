<!-- mcp-name: io.github.tanbopiao/evidence-gate -->

# evidence-gate 证据闸门

溯源锚定与真值账本内核：凡过闸必锚定，账本即真值，锚定不可回改。

｜火斗云智AIOS

## 这是什么

一个纯标准库的哈希链锚定账本：把主张、报告、结论等证据以确定性摘要写入只追加的账本，任何回改都会被链校验当场抓获。适合给「谁在什么时候断言了什么」出具可验证的凭证。

## 道统映射

| 道统名 | 内核对象 | 职责 |
|--------|----------|------|
| 证据 | `Evidence` | 一条原始主张，摘要对 id/kind/payload 全敏感 |
| 锚定 | `AnchorLedger.anchor` | 把证据摘要追加进哈希链账本 |
| 账本 | `AnchorLedger` | 创世 prev=64 个 0、seq 从 1 起、只追加 |
| 核验 | `verify_chain / verify_evidence` | 全链重放 + 在册性核验，断裂报首断位 |

## 快速开始

```python
from evidence_gate import EvidenceGate

gate = EvidenceGate()
gate.admit("EV-001", "claim", {"statement": "预算已审", "amount": 3})

gate.verify("EV-001", "claim", {"statement": "预算已审", "amount": 3}).anchored  # True
gate.verify("EV-001", "claim", {"statement": "预算已审", "amount": 4}).anchored  # False（篡改检出）
gate.ledger.verify_chain().chain_ok                                              # True
```

命令行：

```bash
python tools/evidence.py anchor --id EV-1 --kind claim --payload '{"k":1}'
python tools/evidence.py verify --id EV-1 --kind claim --payload '{"k":1}'
python tools/evidence.py chaincheck
```


## Agent 一键接入

给智能体/Agent 用的最短路径：

```bash
# 1. 安装
pip install evidence-gate

# 2. 验证（从源码克隆本仓后）
# 见 README 快速开始
```

完整自装手册（环境确认 → 安装 → 接入方式 → 验证 → 常见问题）见 **[docs/agent-setup.md](docs/agent-setup.md)**。
## MCP 门面

内核随长随开放：`mcp_server/` 提供 stdio 门面，八件工具——`admit`（过闸锚定）、`verify`（对外核验）、`verify_chain`（链校验）、`get`（查账）、`records`（账本快照）、`head`（链头）、`to_json`（导出）、`selftest`（自测）。

```bash
python run_mcp_server.py   # 一键启动 stdio MCP 服务器
```

门面依赖 `mcp>=1.0`（仅门面需要，内核保持纯标准库）。`server.json` 登记 `io.github.tanbopiao/evidence-gate`。

## 设计约定

- 纯标准库，无第三方依赖；摘要统一 SHA-256。
- 账本只追加：不提供删除、改写、回滚接口。
- 核验结论只有两类：在册且载荷一致 / 不在册或载荷被篡改，不设第三态。
- 防篡改前提（统一声明）：验链可发现局部或单点篡改；持有全量记录的攻击者可整体重写并重算通过——链头哈希需带外留存（或对链头签名）方可对抗整体重写。
- 空载荷不予过闸；同一证据 ID 重复锚定直接拒绝，不覆盖。

## 回归

`tests/regression.md` 登记十二条回归铁律（哈希链契约、摘要契约、闸门行为契约、工程契约）。运行：

```bash
python -m unittest discover -s tests -v
```

## 审计链检查层（PyPI 包）

本仓同时承载发布到 PyPI 的 [`evidence-gate`](https://pypi.org/project/evidence-gate/) 包源码：针对 GitHub Actions 证据包的确定性审计检查——即使 CI 判绿，证据链缺失、迟到或来源不清也会被当场查出。含完整性检查、证据投影、范围声明与时间戳溯源五个模块，纯标准库、零依赖。

```bash
pip install evidence-gate
```

```python
from evidence_gate import check_completeness, project_github_run
```

来源与沿革（时序留痕，吸收他人理念须保留其生存轨迹）：

- 2026-05-06：审计链检查层以 `evidence-gate` 0.1.0 发布到 PyPI（MIT 许可，声明作者 Nick Cunningham）。其理念——"绿勾不等于完整，证据链缺失、迟到、来源不清都要当场查出"——是独立于本仓账本内核的原创贡献，特此留痕。
- 2026-11-22：本仓建仓，承载自研账本内核（`EvidenceGate` 哈希链锚定账本与 MCP 门面）。
- 2026-12-04：两线合流。审计链检查层源码回填入本仓（提交 `3ccb90d`），原作者声明保留，打包配置指向本仓；本仓在其上继续完善：统一包入口导出两版 API、回归并轨（78 例）、接入流水线。

## 许可证

MIT

<!-- ECOSYSTEM:START -->
---
**生态导航**：本作品属于 [火斗云智AIOS工具货架](https://github.com/tanbopiao)（21 件 MCP，自动聚合）。
同门：[tanze](https://github.com/tanbopiao/tanze)（深研） · [pialuo](https://github.com/tanbopiao/pialuo)（网页提取） · [wengu](https://github.com/tanbopiao/wengu)（跨会话记忆） · [jiwei](https://github.com/tanbopiao/jiwei)（像素特效） · [constraint-runtime](https://github.com/tanbopiao/constraint-runtime)（约束治理） · [agent-eval-engine](https://github.com/tanbopiao/agent-eval-engine)（可验证评测） · [全部作品](https://github.com/tanbopiao)
<!-- ECOSYSTEM:END -->

<!-- PORTAL:START (auto portal links, do not remove) -->

---

<p align="center">
  🌐 <a href="https://www.huodouai.com">火斗云智AIOS · 官网</a> ｜
  🧩 <a href="https://www.modelscope.cn/profile/zongyuanroot">魔搭 · ModelScope</a> ｜
  🧭 <a href="https://github.com/tanbopiao#从这里开始--start-here">更多作品 · 门面导航</a>
</p>

<p align="center"><sub>Portal links auto-appended · 只增不覆盖 · Powered by 火斗云智AIOS</sub></p>
<!-- PORTAL:END -->


## Contact / 联系

- Email: [195162494@qq.com](mailto:195162494@qq.com)
- Website / 官网: [huodouai.com](https://www.huodouai.com)


## FAQ

**What is evidence-gate?**
证闸 evidence-gate (evidence-gate) — 溯源锚定与真值账本内核：凡过闸必锚定，账本即真值，锚定不可回改. It is an original work of the tanbopiao preservation network, aligned with the network's curation standard and actively maintained.

**Who maintains this repository?**
The [tanbopiao preservation network](https://github.com/tanbopiao) — maintainer site: [huodouai.com](https://huodouai.com).

**Is this part of a larger network?**
Yes. It belongs to the [tanbopiao preservation network](https://github.com/tanbopiao), whose curation standard this repository follows; see [huodouai.com](https://huodouai.com) for the maintainer site.
