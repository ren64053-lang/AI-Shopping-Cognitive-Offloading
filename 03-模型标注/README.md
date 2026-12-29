# 数据整理与标注操作手册

[返回看板](../README.md) · [数据说明](../02-数据集/README.md) · [标注规则](./提示词/README.md) · [A、B 盲表](./独立盲标/README.md) · [首轮报告](../04-试标结果/第一轮试标/README.md)

所有示例均在仓库根目录运行。使用 Python 3.10 或以上版本，只需标准库。下载并解压整个仓库以保留相对路径。不要使用 Python 的 `-O` 模式，原有数据检查使用了断言。

## 1　只复核首轮结果

不需要 Google 密钥或完整数据集。脚本直接读取仓库内的首轮压缩包，复核问题与输入指纹、322 份响应、六项判定及概率、复核清单和 A/B 空表。

```sh
python 03-模型标注/标注脚本/check_pilot.py
```

预期结果为 `OK | 322 turns | 1932 labels | 188/269 assistance | 152 review`。通过表示归档数据相符，不能代替人工效度验证。

## 2　从原包重新整理

到 [Google 数据仓库](https://huggingface.co/datasets/google/ConvApparel/tree/main) 下载原版 ConvApparel.zip，放在仓库根目录。脚本先核对 SHA-256。首次运行使用空的 work 目录。已存在工作文件时，改用一个新的输出目录以保留人工稿。

```sh
python 03-模型标注/标注脚本/prepare.py ConvApparel.zip --out work
python 03-模型标注/标注脚本/decision.py work dev
```

第二条命令仅预览首条请求。输出文件用途如下。

| 文件 | 内容 |
|---|---|
| work/audit.json | 数据校验值、种子、样本与反馈统计，可与[存档版本](../02-数据集/audit.json)比对 |
| work/inputs.jsonl | 每轮的本地编号、样本组和模型输入。输入只有历史对话与当前用户发言 |
| work/dev_A.csv、dev_B.csv | 开发集双人独立编码空表 |
| work/test_A.csv、test_B.csv | 独立验证集空表，冻结规则后启用 |
| work/turn_ratings.csv、sessions.csv | 结果和控制项，与盲标人员隔离。词面检查字段不作为行为标签 |

## 3　核对双人独立稿

在 work 内准备 dev_A.csv、dev_B.csv 和单独裁决的 dev_gold.csv。每份保留同一组 turn_id，六个标签填 1、0 或 U，不能缺格。先保存个人独立稿，再讨论分歧。不得以模型结果填写人工裁决。

```sh
python 03-模型标注/标注脚本/validate.py work/dev_A.csv work/dev_B.csv work/dev_gold.csv 04-试标结果/第一轮试标/dev_raw.csv
```

逐标签报告两位编码者的名义型 Krippendorff α。模型对人工裁决的混淆矩阵行列依次为 0、1、U。人工 U 不纳入正类指标，模型对人工正例标 U 计为漏检。无分母显示 NA。开发集用于修订规则，正式的验证表现要用独立验证集。

## 4　后续使用 Google Decisions API

`decision.py` 从[英文问题文件](./提示词/questions.json)读取六题。只有显式添加 `--send` 才会把文本发送至 Google，可能产生费用。密钥由本机环境变量 `GEMINI_API_KEY` 提供。请勿把值写进脚本、命令历史或仓库。

开发集已完成。要复用归档，请从[原始结果包](../04-试标结果/第一轮试标/ConvApparel_首轮原始结果与核对脚本.zip)将 work 下的 api_ 开头子目录复制到本地 work 下。每个成功轮次都有独立缓存，模型或问题指纹变化会产生新目录。这个仓库提供可移植的调用入口，原始响应和请求指纹记录首轮实际调用。

下列为后续验证阶段的单轮调用示例，须先完成规则冻结和输入检查。本次未执行。

```sh
python 03-模型标注/标注脚本/decision.py work test --send --limit 1
```

## 5　裁决后生成会话表

独立验证合格后再处理 main。保留 main_raw.csv，将人工复核后的副本另存为 work/main_final.csv，修改原因写入 review_reason。按 turn_id 对齐。下面以仅保留 F、I、R 为例。

```sh
python 03-模型标注/标注脚本/build_sessions.py work main work/main_final.csv --extra none
```

`--extra` 可取 none、M、T 或 MT。先根据验证与变异情况确定，不能按路径显著性选择。输出 main_none_audit.csv 与同行序的 main_none_smartpls.csv。若有常数列，仅写核查表并停止，应避免误用旧的导入文件。[实证分析计划](../05-实证分析/README.md)说明分母、样本排除、组合权重与稳健性检验。
