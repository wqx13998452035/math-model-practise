# Smoke Interference Solution

Python工程用于求解2025年高教社杯A题《烟幕干扰弹的投放策略》。

## 运行

```bash
python3 smoke_interference_solution/src/main.py --all
```

也可单独运行：

```bash
python3 smoke_interference_solution/src/main.py --problem 1
```

## 输出

- `results/q1_result.json` 至 `results/q5_result.json`：每问策略和遮蔽时长。
- `results/result1.xlsx`、`result2.xlsx`、`result3.xlsx`：按附件模板填写的结果。
- `results/*_occlusion.png`：遮蔽比例时间曲线。
- `results/*_scene.png`：三维轨迹示意图。
- `docs/modeling_idea.md`：数学模型说明。
- `docs/final_report_outline.md`：论文写作提纲。

默认有效遮蔽阈值为圆柱采样点遮蔽比例 `0.8`，最终评价步长为 `0.1 s`。
