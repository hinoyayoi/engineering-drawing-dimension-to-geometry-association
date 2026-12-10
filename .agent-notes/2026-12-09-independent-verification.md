# 拆分验证入口与汇总报告

- 将几何和 OCR 依赖放到 `requirements/`。OCR 清单引用基础清单，三个 PowerShell 入口共用环境准备逻辑。
- 将几何编号和标注 OCR 的命令分开。`run_all` 复用两条工作流并同页嵌入各自报告。
- 五项回归测试通过。样图的独立和联合产物一致，OCR 人工对照命中 58/58。在 Edge 中验证了两个内嵌报告，三个 Windows PowerShell 入口均通过实跑。
