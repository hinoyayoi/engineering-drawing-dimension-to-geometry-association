# 视图切片迁入主干模块结构

- 将切片实现从 `src/edslice/` 迁入 `drawing_association/slicing/`，包内按职责拆分为图元数据、PDF 提取、家具识别、聚类、文字归属、渲染和单页流程。
- 工作流放在 `drawing_association/workflows/slice_drawing.py`；命令行入口拆为批量 `scripts/run_slices.py` 和单图 `tools/slice_drawing.py`。
- 按 `AGENTS.md` 为函数补齐中英双语职责说明和逐个入参说明，为模块常量与关键算法补充双语注释。
- 移除 `pyproject.toml` 和 `src/`，依赖并入 `requirements.txt`，新增 `pypdfium2`、`numpy`、`scipy`、`pillow`。
- 测试改为 `unittest`，新增合成 PDF 的端到端切片和批量失败隔离用例；测试全部使用合成数据。
- 验证：`python -m unittest discover -s tests -v` 共 21 项通过；合成 PDF 的批量入口和单图入口均生成 3 张切片及 `results.json`。
