# 工程图尺寸标注与几何实体关联

Engineering Drawing Dimension-to-Geometry Association

给定一批矢量 PDF 工程图和其中一个尺寸标注 ID，定位该尺寸所引用的二维几何实体，返回实体 ID、具体锚点和关联置信度。线性尺寸可以引用两处端点或边，直径尺寸可以引用圆及其圆周锚点。同一标注存在多个合理解时，保留按置信度排序的候选关联。

## 首版范围

- **输入**是矢量 PDF。配套 DWG 用于导出 PDF、生成训练标签并校验标签。
- **输出**按尺寸类型表达引用角色和数量，目标覆盖工程图中的各类尺寸。每条关联可追溯到原 PDF 页面和视图。
- **首个验证**选一张复杂矢量 PDF，给重建的几何实体和锚点编号，在一个尺寸密集区域验证关联。阶段验收按[项目规划](docs/ROADMAP.md)执行。

## 已实现

- 矢量 PDF 视图级切片（Python）：按视图裁出 PNG，排除图框、标题栏/明细表和技术要求文字，参数说明单独成片。用法与设计见[切片工具](docs/SLICING.md)。

## 阅读顺序

1. [技术路线](docs/TECHNICAL_DESIGN.md)定义数据、处理流程和模型任务。
2. [项目规划](docs/ROADMAP.md)列出 PoC 到模型评估的工作顺序和验收条件。
3. [贡献规范](CONTRIBUTING.md)和 [AGENTS.md](AGENTS.md)说明如何提交变更、管理样本和验证结果。
4. [切片工具](docs/SLICING.md)说明已实现的视图切片、输出格式和已知限制。

## 代码目录

| 目录 | 职责 |
| --- | --- |
| `drawing_association/geometry/` | 提取 PDF 路径，生成线段和锚点 |
| `drawing_association/slicing/` | 检测视图区域并导出 PNG 切片 |
| `drawing_association/evaluation/` | 比较基线与本次运行的页级数据 |
| `drawing_association/visualization/` | 生成编号叠图、页面预览和 HTML 报告 |
| `drawing_association/workflows/` | 编排单图提取、批量运行和视图切片 |
| `scripts/` | 批量运行命令行入口 |
| `tools/` | 兼容已有单图提取命令 |
| `tests/` | 回归测试 |

## 运行几何编号 PoC

### Windows PowerShell

在仓库根目录运行以下命令，处理一张样图并打开报告。

```powershell
.\scripts\run_cases.ps1 -InputPath .\data\poc.pdf -OpenReport
```

脚本会自动复用项目内的 `.venv`，缺少环境时用 Windows 的 `py` 启动器创建。首次运行及 `requirements.txt` 变化时会安装依赖。

省略 `-InputPath` 时递归处理 `data/`，默认将报告写入 `outputs/cases/report.html`。用 `-OutputPath` 指定输出目录，用 `-BaselinePath` 指定基线目录。相对路径以仓库根目录为准。

如果 Windows PowerShell 的执行策略阻止直接运行脚本，可以用以下命令。这里的执行策略只对新启动的 PowerShell 进程生效。

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\run_cases.ps1 -InputPath .\data\poc.pdf -OpenReport
```

### Python 命令

使用 Python 3.10 或更新版本。在仓库根目录执行命令，按目录运行一批 PDF 样图。脚本会递归读取 `data/`，也可以用 `--input data/poc.pdf` 只运行一个文件。

```sh
python -m pip install -r requirements.txt
python -m scripts.run_cases --output outputs/baseline
python -m scripts.run_cases --output outputs/current --baseline outputs/baseline
```

在浏览器中打开 `outputs/current/report.html`，逐页并排看原图和叠图。报告按相对路径匹配案例，标出页级数据相同、变化、新增和移除的案例，并列出线段及叠图编号数量。即使数量相同，坐标或锚点的变化也会标记。单个 PDF 失败时，其余案例会继续，命令以非零状态退出。机器可读结果在 `results.json`。

每个案例目录下的 `drawing.json` 保存路径、描边线段 ID、端点和中点。坐标以旋转后页面左上角为原点，附带原始 PDF 坐标变换。`overlay.pdf` 显示间距足够的线段编号，每页省略页码前缀。单图提取仍可用 `python tools/number_drawing.py data/poc.pdf outputs/poc`。

当前覆盖底层图元提取和视图级切片。曲线命令保留在原始路径中，语义轮廓重建和尺寸关联待验证。

## 运行视图切片

在仓库根目录执行，按目录批量切图或只处理一个 PDF：

```sh
python -m pip install -r requirements.txt
python -m scripts.run_slices --input data --output outputs/slices
python tools/slice_drawing.py data/poc.pdf outputs/poc-slices
```

`scripts/run_slices.py` 把每个案例写到 `outputs/slices/cases/<相对路径>/`，并生成 `results.json`；单图入口直接写到指定目录。两个入口都支持 `--dpi`、`--padding` 和 `--pages`。切片、叠图和 `slices.json` 的格式见[切片工具](docs/SLICING.md)。

当前已实现矢量 PDF 的视图级切片工具和几何编号 PoC；尺寸关联、标签工具、训练和推理待实现。
