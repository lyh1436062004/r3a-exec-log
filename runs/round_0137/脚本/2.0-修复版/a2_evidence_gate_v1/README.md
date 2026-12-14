# A2 检索后证据准入

主入口是 `apply_a2.py`。传入原问题和已返回的记忆列表。原始检索、写库和召回排序留在调用方。输出包含最终回答、是否在生成前拦截，以及可审计的证据标识和动作。所有在线生成、估计、评审及重试都显式使用 `deepseek-flash`。网络请求发往原生接口，HTTP 守卫会检查目标域名和出站模型。

## 接入

代码位于项目内的 `脚本/2.0-修复版/a2_evidence_gate_v1`，依赖 `脚本/longmemeval_flash_v1` 原有适配器、矩阵、裁判，以及 `github/HaluMem/eval/prompts.py`。实验副本按同样位置放回项目即可运行。离开原项目时，配对统计可以单独复现。

输入 JSON 只接收 `question`、`raw_memories`、`system_kind` 三个字段。`system_kind` 填 `memos` 或 `longmemeval`。前者使用原始事实、偏好与偏好理由字段。后者使用原始消息和会话日期，问题中保留提问日期。输入记录不得打乱位置编号。

```powershell
$py = "D:\conda_envs\o1\python.exe"
$src = "脚本/2.0-修复版/a2_evidence_gate_v1"
$out = "outputs/a2_evidence_gate_flash_v1"
& $py -B -X utf8 "$src/apply_a2.py" "input.json" --preset primary
```

在线入口使用本地环境变量 `DEEPSEEK_API_KEY`。不提供已对齐的 Flash 估计时，入口调用原估计器提示完成关系估计。嵌入服务可在 `admit` 中传入附带原始输入摘要的估计，调用方可在 `decision.answer(api)` 之前检查准入结果。下列示例仅要求已有原始检索结果。

```python
from apply_a2 import admit, LiveFlash, connect

with connect() as client:
    api = LiveFlash(client)
    decision = admit(question=question, raw_memories=raw_memories,
                     system_kind=source_kind, api=api, preset="primary")
    answer = decision.answer(api)
```

| 设置 | MemOS | 会话记录 |
| --- | --- | --- |
| primary | 事实题核验支持强度，推断题区分事实和迁移建议 | 低支持、范围不完整且少于三个匹配会话时限制开放计数 |
| conservative | 事实题使用较严格证据规则，应用题使用首版规则 | 对上述开放计数取消会话数量例外 |
| no_count_veto | 与主方案相同 | 保留证据选择，取消整题计数拦截 |

这些设置在两个固定池上评估。会话数阈值来自本轮开发，不表示三个会话足以证明一个集合穷尽。新的检索分布需要独立评估。空检索会返回证据不足。网络故障抛出错误，避免把服务异常记成模型漏答。

## 离线复现

仅需要 Python 和 NumPy 即可从无原文的逐题表重算总数、分组指标和配对区间。执行该命令不会访问 API。

```powershell
& $py -B -X utf8 "$src/metrics.py" "$out/paired.csv" "$out/recomputed.json"
```

在拥有原项目与本地缓存的工作区可按下列顺序校验。各命令均不新发模型请求。重建提示时必须匹配原始池摘要、估计、模型参数和每次请求的散列。主实验的判分与同批重评分别重放。

```powershell
& $py -B -X utf8 "$src/test_gate.py"
& $py -B -X utf8 "$src/test_metrics.py"
& $py -B -X utf8 "$src/frozen.py"
& $py -B -X utf8 "$src/run_gate.py" --name calibrated --split all --offline --verify --workers 4
& $py -B -X utf8 "$src/verify_deployment.py"
& $py -B -X utf8 "$src/rejudge.py" --offline --verify --workers 4
& $py -B -X utf8 "$src/repeat_answer.py" --offline --verify --workers 4
& $py -B -X utf8 "$src/collect.py"
& $py -B -X utf8 "$src/audit.py"
& $py -B -X utf8 "$src/report.py"
```

## 实验组成

- `frozen.py` 验证原始池与参照标签，按用户或题号家族分组，并从原始 Flash 关系估计重建矩阵动作。附加的证据完整条件只在指标汇总时使用。
- `controller.py`、`scoped.py` 处理记录来源、原文选择、时间和问题用途。`admission.py` 只传回可回查的位置编号和有限状态。核验结果含不存在的编号时保留原视图。`license.py`、`gate.py` 确定能用哪些信息和何时提示缺失。
- `control.py`、`run_gate.py` 提供开发消融和同题实验。`flash.py` 统一模型、出站校验、本地断点和匿名评分。`freeze.py` 在本轮复核前写入主配置、原依赖摘要和开发结果摘要。没有冻结的变体不能加入该轮复核。
- `rejudge.py` 在独立的本地缓存空间重新盲评既有回答。`audit.py` 核验调用记录和实际模型。`collect.py` 输出无原始对话的配对表。`metrics.py` 从表独立重算结果。`verify_deployment.py` 检查三个入口设置与实验逐题一致。
- `repeat_answer.py` 在另一套缓存中仅重复最终生成。此项固定主方案的全部证据判断和准入动作。`report.py` 将逐题表生成为离线交互报告，可切换全量、留出与证据覆盖子集。

复核配置由 `locked_plan.json` 固定。研究记录在同级输出目录的 `PROTOCOL.md`、`RESULTS.md`、`development.csv` 和 `summary.json`。本地 `local/` 中的回答、API 响应缓存和调用明细不随执行日志上传。
