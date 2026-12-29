# ConvApparel 数据与字段

[返回看板](../README.md) · [样本核查 JSON](./audit.json) · [整理脚本](../03-模型标注/标注脚本/prepare.py) · [操作步骤](../03-模型标注/README.md)

从 [Google 数据仓库](https://huggingface.co/datasets/google/ConvApparel/tree/main) 取得原版 `ConvApparel.zip`。完整压缩包与正式样本对话不在本仓库。校验值见 audit.json，固定抽样种子为 `20261229`。

## 二、原始数据与可用样本

选用 Google [数据仓库](https://huggingface.co/datasets/google/ConvApparel/tree/main)原版 ConvApparel.zip，保留校验值。另行发布的 V2 不并入分析。

Meshi 等（2026）的[ConvApparel 原文](https://aclanthology.org/2026.eacl-long.244/)报告 897 人、4,146 场会话、14,736 轮互动。参与者完成任务后逐轮回顾感受。公开文件没有参与者编号，自建会话编号不能识别同一人。

### 同一压缩包中有两版问卷

| 原始文件复算 | 早期版 | 后期版 | 处理说明 |
| --- | --- | --- | --- |
| 问卷版本号 | 20250506 | 20250523 | 按 version 分开 |
| 会话数 | 1,036 | 3,110 | 每场含多轮 |
| 总轮数 | 4,537 | 10,199 | 英文对话 |
| 未勾选任何感受的轮数 | 479 | 516 | 排除该轮结果 |
| 同时勾选满意和不满意 | 无此选项 | 63 | 主口径排除 |
| 有效感受轮数 | 4,058 | 9,620 | 构成分母 |
| 有效轮中勾选满意的轮数 | 1,669 | 5,312 | 构成分子 |
| 至少有一轮有效的会话数 | 989 | 3,067 | 未扣试标样本 |
| 各会话满意勾选率的均值 | 42.05% | 58.46% | 每场等权 |

后期版增加了 Unsatisfied 等选项。两版单独分析，不能把差距解释成系统质量提升。题目见[原文附录 C.3](https://aclanthology.org/2026.eacl-long.244.pdf#page=23)。按 JSON 各版本元数据和实际记录复核。

### 后期版的样本流向

先按固定种子抽出 200 场盲测，再从不与盲测共享相同用户发言序列的会话中抽 100 场开发。剩余 2,810 场进入主分析池，其中 35 场无有效结果，打标前最多可用 2,775 场。无有效请求、关键标签无法裁决等情况会继续减少样本。

| 用途 | 标识 | 会话 | 轮次 | 可计算 SAT 的会话 |
|---|---|---:|---:|---:|
| 开发与试标 | dev | 100 | 322 | 98 |
| 独立验证 | test | 200 | 652 | 194 |
| 正式研究 | main | 2,810 | 9,225 | 2,775 |
| 早期版本补充 | early | 1,036 | 4,537 | 989 |

## 六、从原始 JSON 整理到会话宽表

以原始数组顺序生成 sid，按会话内序号生成 turn_id。每一轮只对应一个 sid。先按会话和轮次对齐行为标签，再聚合。末尾评分和逐轮评分来自不同层级，不能将同一任务评价重复当作多条独立结果。

| 整理对象 | 字段或文件 | 检查点 |
| --- | --- | --- |
| 来源与条件 | task_id、version | 从 task_id 拆出品类与助手条件。后期版共有 2,472 场 good，638 场 bad。按问卷版本拆分。 |
| 行为输入 | inputs.jsonl | 含 turn_id、split 与 input。仅将 input 和固定问题发给模型。split 不进入提示词。 |
| 结果表 | turn_ratings.csv | 按英文完整题名或实际感受选项读取 ratings。未勾选的选项常常没有键。不要直接查找名为 feeling 的数组。 |
| 会话控制项 | sessions.csv | 保留商品类别、助手条件、轮数、有效感受数等。found 仅表示找到愿考虑的商品。缺失保持为空。 |
| 裁决与合并 | final_labels.csv | 每轮一行，保留 E、M、F、I、R、T。用 1、0、U 表示有、无、未解决。保留原始概率及修改日志。 |

### 两套分母必须分别计算

行为指标。 令 N 为会话内 E＝1 的轮数。每类行为占比等于该类被判有的有效轮数除以 N。N 为 0 时不入模。辅助行为并集 a_any 只计每轮一次。任一必要标签待定时先复核，仍无法裁决则排除该会话并报告。

满意勾选率。 对每轮查找版本允许的感受选项。完全空白、同时勾选 Satisfied 与 Unsatisfied 的轮次不进主分母 D。其余有感受记录的轮次中，勾选 Satisfied 的轮数记 S。SAT＝S / D。D 为 0 时缺失，SAT 为 0 仅表示未勾满意。

算例。 4 轮中有 3 轮是有效购物请求。第 1 轮 F，第 2 轮 F 和 R，第 3 轮仅陈述需求。则 F 占 2/3，R 占 1/3，a_any 占 2/3。若 4 轮中只有 2 轮有有效感受且 1 轮勾选满意，SAT 为 1/2。

## 数据来源与加工说明

Meshi, O. 等（2026），[ConvApparel: A Benchmark Dataset and Validation Framework for User Simulators in Conversational Recommenders](https://aclanthology.org/2026.eacl-long.244/)，EACL，5270–5304。原始数据来自 [Google ConvApparel](https://huggingface.co/datasets/google/ConvApparel)。

仓库中所含的对话摘自原版任务，经过拆轮、去除本轮回答和结果、生成编号及盲标表等处理。数据卡标注 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，论文附录 C 写作 [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)。本包衍生对话材料采用 CC BY-SA 4.0 标注，公开再分发前应向发布方核实对应版本。课题组共享时保留出处、版本、处理说明和许可链接。
