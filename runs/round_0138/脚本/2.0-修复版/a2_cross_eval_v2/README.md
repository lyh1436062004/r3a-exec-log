# A2 检索后记忆准入与跨方法实测

北京时间 2026 年 12 月 15 日。运行目录为项目根目录，结果位于 [outputs/a2_cross_eval_flash_v2](../../../outputs/a2_cross_eval_flash_v2)。

- [25 页总报告](../../../outputs/a2_cross_eval_flash_v2/A2_full.pdf) 包含可点选的目录、两份实测报告和技术汇报。第 2 页起是主实验，第 12 页起是论文数据集对照，第 20 页起是技术图与汇报。
- [离线交互报告](../../../outputs/a2_cross_eval_flash_v2/report.html) 可切换数据集、证据覆盖、题型、对照分母及误用和漏答的相对损失。
- [主实验及六方法双池对照](../../../outputs/a2_cross_eval_flash_v2/RESULTS.md) 与 [论文原数据集上的同题对照](../../../outputs/a2_cross_eval_flash_v2/TRANSFER.md) 另附十页和八页 PDF。
- [技术图](../../../outputs/a2_cross_eval_flash_v2/A2_route.pptx) 为一页可编辑原生形状。[六页汇报](../../../outputs/a2_cross_eval_flash_v2/A2_technical.pptx) 包含技术图、矩阵算例、三个主结果与六种移植方法的对照。

## 只复算数字

`check_tables.py` 只依赖 Python 标准库。只取执行日志的这一轮目录即可复算主表和外部对照。它检查匿名逐题记录、基准样本数、分组隔离、转移矩阵、汇总分数、三方的题号交集和结果文件的 SHA-256。匿名记录不能用来重判答案。

```powershell
$py = 'D:\conda_envs\o1\python.exe'
$src = '脚本/2.0-修复版/a2_cross_eval_v2'
$out = 'outputs/a2_cross_eval_flash_v2'
& $py -B -X utf8 "$src/check_tables.py" $out
```

如需逐项核对交付文件，安装 PyMuPDF 与 python-pptx 后运行 `check_delivery.py`。它核验合订本内页、目录、原生图形、文件摘要与报告链接。默认只读。重新构建整套文件时才使用 `--record` 为该次构建另存摘要。

## 接入新问题

入口 [apply_release.py](apply_release.py) 只接收问题、已检索记录和记录格式。它没有检索、改写记忆、写库或访问参考答案的能力。可以先调用 `plan` 检查预生成决策，再由 `prepared.answer(api)` 生成。命令行对新问题使用原生 Flash，会产生 API 费用。密钥从进程环境的 `DEEPSEEK_API_KEY` 读取，不写入输入、缓存或日志。

```python
from apply_release import LiveFlash, connect, plan

with connect() as client:
    api = LiveFlash(client)
    prepared = plan(question=question, raw_memories=records, system_kind="longmemeval", api=api)
    answer = prepared.answer(api)
```

| system_kind | 输入记录 | 作答前处理 |
| --- | --- | --- |
| `memos` | 按检索顺序提供 `memory_value` 或 `preference`，可带 `memory_key`、时间、偏好理由 | 沿用核验过的画像分支。事实需要对齐，应用建议与个人事实分开。 |
| `longmemeval` | 每条含 `content` 和 ISO 格式的 `event_time`。保留原说话人及提问时间。 | 检查问题范围、原文 ID 和缺失项。有限定的可用事实优先采用限定回答。 |
| `dated_blocks` | 每条含 `content`，发言形如 `[日期] user: 内容`。记录可带时间，时间可在各发言内。 | 从片段恢复角色和时间，核验时间差、相反证据和更新关系。 |

```powershell
& $py -B -X utf8 "$src/apply_release.py" 'input.json'
& $py -B -X utf8 "$src/apply_release.py" 'input.json' --conservative
```

`--conservative` 仅影响会话格式，保留较多拦截。主版为 `release`，保守对照为 `safe_release`。在线运行重估关系。复核使用冻结的 Flash 估计，BEAM 的估计来自原百炼快照，生成和评审来自本轮原生 Flash。在线运行与缓存回放可能因服务版本和生成波动而不同。

## 本地无费用校验

开发环境为 Windows、Python 3.12.13、项目已有 o1 环境。新增局部依赖在结果路径的 `local/pkg` 和 `local/qa_tools`，不进仓库。[requirements.txt](requirements.txt) 列出本轮直接用到的主要包。生成报告和图不需要在线模型。交互回归使用本机 Chrome 或 Edge，PPT 导出使用本机 PowerPoint COM。

除仅复算数字外，脚本依赖原项目 `脚本/2.0-修复版/a2_evidence_gate_v1`、`脚本/longmemeval_flash_v1`、`脚本/ab_bailian_v1`、`脚本/3.0`、`github/HaluMem/eval` 及它们的本地数据。旧实验路径包括 `outputs/a2_evidence_gate_flash_v1`、`a2_mvp_v1`、`halumem_a2_rule_estimator_v1`、`longmemeval_full_external_v1` 和 `ab_bailian_v1`。只拿执行日志时，原始记忆、模型响应及请求数据库均不随附。

```powershell
& $py -B -X utf8 "$src/test_cross_eval.py"
& $py -B -X utf8 "$src/fetch_public.py"
& $py -B -X utf8 "$src/external_data.py" --verify
& $py -B -X utf8 "$src/prepare_beam.py"
& $py -B -X utf8 "$src/verify.py"
& $py -B -X utf8 "$src/verify_release.py"
& $py -B -X utf8 "$src/extension_status.py"
```

- `fetch_public.py` 默认校验已下载的 51 个公开文件。缺少原始公开文件时可加 `--download` 按清单获取，核对长度和哈希。只把外部 Python 文件作为数据用 AST 解析。`external_data.py --verify` 从源文件重建 9 种视图并逐项比对，其中 Oracle 原会话视图仅备查，实际测试用前五条。
- `prepare_beam.py` 以原检索器和缓存重建 1,800 题，核对会话 ID、直答提示摘要、估计请求、解压与压缩字节摘要。原锁定归档存在时不覆盖。
- `verify.py` 在只读模式复算请求键与中间决策，逐题比对裁决、作答和调用顺序。历史回答来自事先对齐的记录。`verify_release.py` 从原始输入另走一次部署入口，核对主版 4,333 题及保守版 500 题。
- `evidence_retention.py` 先用冻结请求重建各方法交给作答端的证据编号，再与原始会话和逐条发言标注核对。`apply_release.run` 的 `visible_units` 只计入实际交给生成器的原文，直接拦截时为零。
- `outcome_audit.py` 仅在评测端比对同题答案文本，分解幻觉与正确、漏答间的净转移。`answer_equivalence.csv` 中的编号只在单题内有意义。若同一文本有不同评分，敏感性分析统一采用表中最左侧的方法标签，历史记录优先，保留原主表。重复评审列来自上一轮直答和上一轮 A2。
- `priority_audit.py` 先重放上一轮开发集 602 对开关矩阵提示的回答。另在本轮 4,333 题上核验矩阵优先级进入复核与生成提示的位置。未发起新的生成，也不推测改动后模型会如何作答。复核提示受优先级影响时，固定复核输出只能用于考察下游输入的直接变化。
- `paper_metrics.py` 依照 MemAdapter 的任务权重计算五项正确率，另报 PS 四项近似失误率和 CoMMA 可答范围的同题 F1。所有评分均取自已存档回答。
- `check_tables.py`、`verify.py` 和 `verify_release.py` 不访问付费接口。模型缓存不可用或复核不符时直接失败。

## 重新生成报告

下列命令使用已有结果重新生成统计与报告。已完成实验的调用和评分不变。`verify.py` 放在数值生成之后，也会校验回复并更新汇总摘要。`render.ps1` 只打开并关闭本轮演示文稿，不改参考文件。

```powershell
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
foreach ($file in 'metrics_core.py','external_summary.py','matched_external.py','paper_metrics.py','sensitivity.py','context_checks.py','evidence_retention.py','outcome_audit.py','priority_audit.py','verify.py','check_tables.py','reports.py','browser_report.py','check_report.py','draw_a2.py') {
    & $py -B -X utf8 "$src/$file"
    if ($LASTEXITCODE -ne 0) { throw "Failed $file" }
}
& "$src/render.ps1" -BaseName A2_technical
$pdfPython = Join-Path $env:USERPROFILE '.cache/codex-runtimes/codex-primary-runtime/dependencies/python/python.exe'
if (-not (Test-Path -LiteralPath $pdfPython)) { $pdfPython = $py }
& $pdfPython -B -X utf8 "$src/bind_report.py"
```

`bind_report.py` 独立于推理环境，使用 ReportLab 4.4.9、pypdf 6.10.0 和 Windows 微软雅黑。检测到 Poppler 时逐页渲染核对。汇编该文件时使用本机已装上述依赖的 Python 3.12 环境。报告正文与合订版使用同一份浏览器打印稿。

## 实验设计与复核边界

`pools.py` 生成通用可见文本，不将 A2 的动作或分数给对照。`long_gate.py`、`evidence_audit.py` 和 `released.py` 分别实现计数覆盖、按问题复核、限定回答。`beam.py` 与 `beam_extensions.py` 处理长对话。`beam_finish.py` 修复裁判的排序输出格式，`beam_time.py` 保留未选用的开发变体。`compare.py` 调用 `memadapter.py`、`methods.py`、`assembly.py`。`external.py` 使用 `transfer_policy.py` 和 `external_score.py` 处理公开数据。推断接口只拿可见字段，计分在回答生成后进行。

[实验方案](../../../outputs/a2_cross_eval_flash_v2/PROTOCOL.md)保留初始方案。[首次会话锁定](../../../outputs/a2_cross_eval_flash_v2/long_locked.json)、[新增复核](../../../outputs/a2_cross_eval_flash_v2/audit_locked.json)、[最终策略](../../../outputs/a2_cross_eval_flash_v2/release_plan.json)、[BEAM 锁定](../../../outputs/a2_cross_eval_flash_v2/beam_locked.json)分别保存变体和摘要。后续会话策略见过先前汇总，不能按全新独立测试解读。对照方法的定义、权重和裁判差异见外部报告。

`inference_costs.csv` 统计单独运行每个方法需要的成功逻辑调用。共享抽取按每个使用方法分别计入，不含预先缓存的旧估计和旧复核，不能用来分摊账单。`audit.json` 按实际请求事件估算费用，含有用量返回的格式修复。API 凭据、私有问题、证据、原始回答和模型缓存始终保留在执行日志之外。

## MemTrapBench 的扩展

本轮原生 API 在扩展时返回 HTTP 402。主表保留六类各 90 个固定哈希前缀，六类各 20 个论文方法对照已完成。完整原始池还缺 469 个直答、473 个 A2 回答配对。只读状态命令不会扣费。

若以后在同一入口获得额度，`external.py --ds trap --arms direct release` 会按键跳过已有结果并发出未完成题所需的新请求。新请求会计费。完成后可运行 `extension_status.py --export-full`，只有全部 1,050 个配对可离线重放时才写入独立的 `extension` 目录。历史主表不做替换。未设置定时任务或无人值守重试。
