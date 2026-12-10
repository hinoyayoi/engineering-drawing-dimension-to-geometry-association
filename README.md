# 工程图尺寸标注与几何实体关联

Engineering Drawing Dimension-to-Geometry Association

给定一批矢量 PDF 工程图和其中一个尺寸标注 ID，定位该尺寸所引用的二维几何实体，返回实体 ID、具体锚点和关联置信度。线性尺寸可以引用两处端点或边，直径尺寸可以引用圆及其圆周锚点。同一标注存在多个合理解时，保留按置信度排序的候选关联。

## 首版范围

- **输入**是矢量 PDF。配套 DWG 用于导出 PDF、生成训练标签并校验标签。
- **输出**按尺寸类型表达引用角色和数量，目标覆盖工程图中的各类尺寸。每条关联可追溯到原 PDF 页面和视图。
- **首个验证**选一张复杂矢量 PDF，给重建的几何实体和锚点编号，在一个尺寸密集区域验证关联。阶段验收按[项目规划](docs/ROADMAP.md)执行。

## 阅读顺序

1. [技术路线](docs/TECHNICAL_DESIGN.md)定义数据、处理流程和模型任务。
2. [项目规划](docs/ROADMAP.md)列出 PoC 到模型评估的工作顺序和验收条件。
3. [贡献规范](CONTRIBUTING.md)和 [AGENTS.md](AGENTS.md)说明如何提交变更、管理样本和验证结果。
4. [切片工具](docs/SLICING.md)说明已实现的视图切片、输出格式和已知限制。

## 代码目录

| 目录 | 职责 |
| --- | --- |
| `drawing_association/geometry/` | 提取 PDF 路径，生成线段和锚点 |
| `drawing_association/annotations/` | 提取并组合 PDF 文字，运行本地 OCR，合并候选 |
| `drawing_association/slicing/` | 检测视图区域并导出 PNG 切片 |
| `drawing_association/evaluation/` | 比较几何基线，核对 OCR 结果与人工参考 |
| `drawing_association/visualization/` | 生成编号叠图、页面预览和 HTML 报告 |
| `drawing_association/workflows/` | 编排单图提取和批量运行 |
| `scripts/` | 几何编号、标注 OCR、视图切片和联合运行的命令行入口 |
| `requirements/` | 按运行方式组织 Python 依赖 |
| `tools/` | 兼容已有单图提取命令 |
| `tests/` | 回归测试 |

## 运行与验收

从仓库根目录运行。默认递归处理 `data/`，也可以指定一个 PDF。

| 运行方式 | 依赖 | 默认报告 |
| --- | --- | --- |
| 几何编号 | Python 3.10 或更新版本，`requirements/base.txt` | `outputs/cases/report.html` |
| 标注 OCR | Python 3.11 或更新版本，`requirements/ocr.txt` | `outputs/annotation-ocr/report.html` |
| 联合运行 | Python 3.11 或更新版本，`requirements/ocr.txt` | `outputs/all/report.html` |
| 视图切片 | Python 3.11 或更新版本，`requirements/slicing.txt` | `outputs/slices/results.json` |

`requirements/ocr.txt` 和 `requirements/slicing.txt` 都引用基础清单，安装时各指定一份即可。

### Windows PowerShell

```powershell
.\scripts\run_cases.ps1 -InputPath .\data\poc.pdf -OpenReport
.\scripts\run_ocr.ps1 -InputPath .\data\poc.pdf -OpenReport
.\scripts\run_all.ps1 -InputPath .\data\poc.pdf -OpenReport
```

脚本会复用项目内的 `.venv`，缺少环境时用 Windows 的 `py` 启动器创建，并按运行方式安装依赖。使用 `-OutputPath` 指定输出目录，`-BaselinePath` 指定几何基线，`-ReferencePath` 指定单图 OCR 人工参考。相对路径以仓库根目录为准。

如果 Windows PowerShell 的执行策略阻止直接运行脚本，可以用以下命令。这里的执行策略只对新启动的 PowerShell 进程生效。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_all.ps1 -InputPath .\data\poc.pdf -OpenReport
```

### Python 命令

几何编号及基线对比

```sh
python -m pip install -r requirements/base.txt
python -m scripts.run_cases --output outputs/baseline
python -m scripts.run_cases --output outputs/current --baseline outputs/baseline
```

标注 OCR 或联合运行

```sh
python -m pip install -r requirements/ocr.txt
python -m scripts.run_ocr --input data/poc.pdf
python -m scripts.run_all --input data/poc.pdf
```

联合运行时可用 `--baseline` 指定几何基线目录，例如 `outputs/baseline` 或上次联合运行的 `geometry/` 子目录。OCR 可用 `--reference` 指定单图的人工参考文件。

视图切片

```sh
python -m pip install -r requirements/slicing.txt
python -m scripts.run_slices --input data/poc.pdf
```

同一个入口也接受目录，例如 `--input data`。当前阶段 `run_all` 汇总整页几何编号和标注 OCR，视图切片通过独立入口验收。

### 查看结果

- **几何编号**逐页并排显示原图和叠图。基线按相对路径匹配案例，标出坐标、锚点等页级变化。每个案例的 `drawing.json` 保存线段 ID、端点和中点，`overlay.pdf` 显示线段编号。单图提取可用 `python tools/number_drawing.py data/poc.pdf outputs/poc`。
- **标注 OCR**可点击原图上的标注框，查看文字、来源、置信度和备选。每个案例的 `annotations.json` 保留文字与页面坐标。使用 `--reference` 或 `-ReferencePath` 时，参考 JSON 数组的每项包含 `text`、`point`（相对旋转后页面左上角）和可选的零基 `page_index`，报告逐条核对文字和位置。
- **联合运行**在 `outputs/all/report.html` 同页展示两种结果。`geometry/` 和 `ocr/` 分别保存各阶段的报告和产物，便于独立验收。
- **视图切片**独立输出视图 PNG、整页复核叠图和 `slices.json`。参数和产物结构见[切片工具](docs/SLICING.md)。

坐标以旋转后的 MediaBox 左上角为原点。纯图形符号识别及尺寸与几何的关联由后续模块处理。
