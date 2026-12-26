# PKPM-MCP Agent Field Report & Offline QA Playbook

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![PKPM](https://img.shields.io/badge/PKPM-2027R1.0.1-green.svg)]()
[![Platform](https://img.shields.io/badge/Host-macOS%20ARM%20%2B%20Win11%20ARM-lightgrey.svg)]()

> **一份来自真实高层工程压测的外部实录**：基于 **PKPM 2027R1.0.1 + `pkpmmcp` + 离线确定性 Python 体检 + 本地大模型 QA + 纯矢量 A3 图框** 的两阶结构工程全流程实测报告、API 避雷清单与可复用开源工具包。

---

## 一、两阶实测基准（从 7 层规则框架到 16 层阶梯退台框剪）

本仓库记录并开源了我们在 **Apple Silicon Mac + VMware Fusion Win11 ARM 虚拟机** 环境下，驱动 PKPM 2027R1.0.1 完成两阶混凝土建筑全流程（PMCAD 建模 → 荷载导算 → SATWE 有限元分析 → `*.OUT` 硬核查 → 砼施工图 A3 导出 → 标准计算书 PDF 编撰）的真实工程压测结果：

| 压测阶段 | 结构体系与复杂度 | 标准层 / 自然层 | 核心工程难点 | 终检结果（`*.OUT` 硬核查） |
| :--- | :--- | :---: | :--- | :--- |
| **第 1 阶** | 7 层规则现浇框架（含 `Main` vs `WithStair` 双模型对比） | 3 / 7 | 双跑实体楼梯刚度对比、楼梯双口径质量守恒（`< 0.5%`）、梁间墙洞口扣减 | `0` 错误 / `0` 警告 / `0` 超限，全绿 `PASS` |
| **第 2 阶** | 16 层阶梯退台框架-剪力墙（61.8 m ＋ 1 层地下室） | 10 / 17 | 地下室顶板嵌固（`MQIANGU=2`）、8.6 m 双层挑空大堂、10F 东退台 ＋ 13F 西退台空中花园、中央核心筒连梁（`BLZ=0.70`）＋四角短翼抗扭剪力墙、竖向混凝土与截面收分 | `0` 错误 / `0` 警告 / `0` 超限，`T3/T1 = 0.7016`，位移角 `1/1278`（≤ `1/800`），位移比 `1.16`（≤ `1.20`），刚重比 `EJd/GH² = 6.07/7.17`（免 P-Δ） |

---

## 脱敏压测配图与数据口径

![前九阶振型周期与扭转周期比独立标尺](assets/01_modal_periods.png)

![含偶然偏心的地震层间位移角包络与CQC剪重比](assets/02_drift_shear.png)

两图依据指定 `satwe_parsed.json` 的历史快照生成，总质量 **12092.6t**，不代表后续补齐板自重的最终锁盘批次。只公开白名单数值，未复制原始报告、图签或身份字段。周期比使用独立无量纲标尺，避免把 **0.85** 与以秒为单位的周期柱混用。红线是本压测模板的核查阈值，适用条件需单独复核。

位移角按地震工况 **1—8** 分向逐层包络（含双向与偶然偏心），X/Y 最不利为 **1/1571、1/1278**。剪重比为 CQC 输出，X/Y 自然层 1 为 **3.08%、2.85%**。纵轴采用 SATWE 自然层序号 1—17，其中 1 为地下室，不能直接对应建筑楼层。

**证据边界**：本文原有“0 警告”来自既有终检记录，当前解析 JSON 没有独立警告字段；刚重比 X/Y **7.17/6.07** 来自既有报告，JSON 的 `gw` 为空，本轮未独立核验。规定水平力工况 14—19 的最大位移比为 **1.16**，与地震反应工况 8 的 `ratio_u=1.22` 属不同工况口径，不能互换。现有解析器本身并未实现本文架构中的全部模板门禁；“12 秒”是既有协作流程记录，本轮没有重新计时。

可复现数据见 [脱敏指标快照](assets/benchmark_snapshot.json)，绘图程序为 [原生 PNG 渲染器](scripts/render_report_visuals.swift)。在 macOS 上可运行：

```bash
mkdir -p out_cards
swift scripts/render_report_visuals.swift assets/benchmark_snapshot.json assets out_cards
```

该程序另输出 4 张 3:4 信息卡及精确绘图文字清单，便于复核与脱敏自检。

---

## 二、双端解耦架构（为何不要让 Win11 Agent 自己翻计算书）

```mermaid
flowchart LR
    A["Win11 ARM 虚拟机<br>PKPM 2027R1.0.1 + pkpmmcp"] -->|"CP1 骨架 / CP2 荷载 / CP3 计算<br>仅拷贝 *.OUT + _README.txt"| B["共享交换目录 (Z:)"]
    B --> C["macOS 离线确定性解析<br>scripts/parse_satwe_out.py"]
    C --> D["JSON 门禁硬核查<br>specs/*.json (12 秒全检)"]
    C --> E["5 组白底矢量 SVG 曲线<br>(周期/位移比/位移角/剪重比/刚度比)"]
    D --> F["本地 Qwen 3.5 9B 零耗额初审<br>(Ollama / think=False)"]
    A -->|"CP4 锁盘导出<br>梁/板/柱墙 PDF+DWG"| G["macOS 无损矢量套图框<br>scripts/make_a3_frame.swift (GB/T 50001 A3)"]
```

**核心设计原则**：
1. **Win11 端只做重建模与求解**，绝不在图形界面里让 Agent 人工翻页读几万行计算书。
2. **宿主机端用确定性脚本做 12 秒硬核查**，所有周期比、位移比、层间位移角、剪重比、柱轴压比和材料等级全部直读 `WMASS.OUT / WZQ.OUT / WDISP.OUT / WV02Q.OUT / WPJ*.OUT` 原件，杜绝手抄误差与“0 错误”假绿灯。

---

## 三、`pkpmmcp` 实测 API 缺陷与避雷报告（Field Report）

以下问题均在 PKPM 2027R1.0.1 真实压测中稳定复现，已整理进 [`docs/PKPMAgent_SOP_and_API_Blacklist.md`](docs/PKPMAgent_SOP_and_API_Blacklist.md)：

| API / 环节 | 实测现象与报错 | 根因定位 | 工程绕行方案 |
| :--- | :--- | :--- | :--- |
| ❌ `AddLineLoadToOneStandFloor` | 传入小数线荷载（如 `6.82 / 8.19 kN/m`）必报 `int_from_float` 校验错 | 服务端 Schema 误限定 `LoadValues: list[int]` | **严禁四舍五入硬灌整数**；改走界面「荷载→梁墙」按同值分组窗口全选 + 轴选替换 |
| ❌ `CreateOrModifyStandFloor`（已有标准层改参） | 调用修改已有标准层混凝土等级时挂死 `120s~240s` 超时，随后触发 PKPM 闪退并撞断 `pkpmmcp` | 服务端对已有标准层参数热更新存在阻塞/崩溃风险（新建空白标准层则可正常返回） | 改已有标准层参数一律走建模界面手工修改，动工前必建 `_bak_*` 备份 |
| ❌ `DelLoadByPolygon` | 报 `list index out of range` | 服务端空索引边界未保护 | 改用 `ModifySlabLoad` 覆盖或置 `0` |
| ⚠️ GUI 视觉操作（`view_image` + 点击） | Agent 弹窗预览图片抢占前台焦点，后续鼠标点击落到预览层；或后台隐藏「提示」模态弹窗锁死顶部页签 | 跨进程焦点抢占 + 模态弹窗遮挡 | 严格执行 **2 次失败 / 3 分钟熔断铁律**：优先底部命令行（`ANAPRE_RUN_PARADEF`、`ANA_2D_LOAD_CHECK`、`SPP_REINFORCE`），遇弹窗 2 次未命中立即交人工 10 秒接力 |

---

## 四、离线 `*.OUT` 核查揪出的 4 类“0 错误”隐蔽工程坑

即使 SATWE 报告 **`0 错误、0 警告、0 超限`**，在两轮压测中离线解析脚本仍连续揪出 4 个极易被忽略的致命隐蔽问题：

1. **标准层墙柱混凝土被隐性重置为 C30**：第 1 轮建模端虽已设 C40/C35，但保存 SATWE 参数弹窗后被覆盖回默认 C30；直读 `WMASS.OUT`「各层构件数量、构件材料和层高」表与 `WPJ*.OUT` 才暴露问题。修正为 1–6 层 C40 / 7–17 层 C35 后，底层柱最大轴压比由 `0.734` 降至 `0.614`。
2. **箍筋停留在过时牌号 HPB235（`JB=JC=210`）**：钢筋信息「全楼修改」下拉单元格对自动化点击无响应，主筋已为 HRB400（360）而箍筋仍为 210；通过 `WMASS.OUT` 硬门禁直接标红拦截。
3. **屋面活荷载默认与雪/风荷载同时组合**：未勾选 GB 50009-2012 第 5.3.3 条开关，导致屋面工况偏保守失真。
4. **共享标准层导致退台空中花园荷载跨层误叠**：6 标准层方案中 10F 东退台覆土荷载误挂到 3–9F，导致 3–9F 质心 X 偏至 `19.610 m`；细化拆分至 10 标准层后质心精确回归平面中心 `18.000 m`，且补齐板自重与填充墙线荷载后模型质量闭环完全自洽。

---

## 五、开源工具快速使用

### 1. 离线解析 SATWE `*.OUT` 并生成矢量 SVG 曲线
```bash
python3 scripts/parse_satwe_out.py <SATWE_OUT_DIR> ./out_parsed \
  --drift-limit 800 --rsw-limit 1.60
```
输出 `satwe_parsed.json`（完整参数、振型、位移、剪力、刚度、抗倾覆）及白底高清矢量 SVG 图表（带规范红虚线限值）。

### 2. 纯矢量无损套标准 GB/T 50001 A3 图框（macOS Swift / PDFKit）
将 PKPM 导出的任意图幅（A4 / A1 / A3）施工图 PDF 无损矢量缩放到标准 **A3 横版（`420×297 mm`，左装订边 `25 mm`，其余 `5 mm`）** 并绘制标准 6 行会签栏：
```bash
swift scripts/make_a3_frame.swift \
  input.pdf output_A3.pdf \
  --org "XX建筑结构设计课程设计" \
  --project "16层阶梯退台框剪结构" \
  --title "第4层梁平法施工图" \
  --no "结施-01" \
  --scale "1:100" \
  --author "Designer" \
  --date "2026-12-26"
```

---

## 六、仓库目录结构

```text
pkpm-mcp-agent-playbook/
├── README.md                                # 本项目总览与压测复盘
├── LICENSE                                  # MIT 协议
├── docs/
│   └── PKPMAgent_SOP_and_API_Blacklist.md   # 双端协作 SOP、API 黑白名单与 4 阶段检查点
├── scripts/
│   ├── parse_satwe_out.py                   # SATWE *.OUT 确定性解析与 SVG 曲线生成器
│   └── make_a3_frame.swift                  # macOS 原生纯矢量 GB/T 50001 A3 套图框工具
└── specs/
    ├── frame_7f_template.json               # 7 层规则框架 SATWE 门禁模板
    └── frame_shear_16f_template.json        # 16 层框剪（带地下室）SATWE 门禁模板
```

---

## 致谢与交流

本项目面向结构工程数字化、PKPM/YJK 自动化测试与工程 AI Agent 社区开源分享。欢迎土木同行、构力科技（PKPM）生态开发者及 AI Agent 工程师提 Issue 交流更多 API 实测案例与规范门禁规则。
