# 矢量 PDF 视图切片

把一张矢量工程图按每个视图所在的区域裁成独立 PNG。切片保留视图内的轮廓、尺寸标注、剖面线、中心线等全部内容；图框、标题栏/明细表、左侧签字栏和“技术要求”这类纯说明文字不切片。参数说明（如 `a=56mm, b=28mm, ...`）作为独立切片保留。

当前实现处理矢量 PDF。切片依赖使用 Python 3.11 或更新版本。

## 代码位置

| 路径 | 职责 |
| --- | --- |
| `drawing_association/slicing/` | 图元提取、图框/标题栏剔除、视图聚类、文字归属和 PNG 渲染 |
| `drawing_association/workflows/slice_drawing.py` | 编排单图和批量切片 |
| `scripts/run_slices.py` | 批量命令行入口 |
| `tools/slice_drawing.py` | 单图命令入口 |
| `tests/slicing/` | 单元测试和合成图端到端测试 |

## 使用

```sh
python -m pip install -r requirements/slicing.txt

# 批量：递归读取 data/ 下的 PDF
python -m scripts.run_slices --input data --output outputs/slices

# 单图
python tools/slice_drawing.py data/poc.pdf outputs/poc-slices
```

常用参数：

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--input` | `data` | 批量入口：一张 PDF 或待递归扫描的目录 |
| `--output` | `outputs/slices` | 批量入口的输出根目录 |
| `--dpi` | `300` | 切片 PNG 分辨率 |
| `--padding` | `8.0` | 切片四周固定留白（PDF 点） |
| `--pages` | 全部 | 1 起始页码，如 `1,3` 或 `2-4` |

## 输出

批量入口把每个案例写到 `outputs/slices/cases/<相对路径>/`，并在 `outputs/slices/results.json` 汇总状态：

```
outputs/slices/
├── results.json
└── cases/<相对路径>/
    ├── page_01/
    │   ├── p01_s001.png
    │   └── ...
    ├── overlay_page_01.png      # 检测框叠回原图，用于人工核对
    └── slices.json              # 每页内容框、标题栏框、切片 bbox 与 PNG 路径
```

单图入口直接写到指定目录，结构相同但不生成 `results.json`。

`slices.json` 中每个切片包含 `slice_id`、`kind`（`view` 或 `parameter_note`）、`bbox_pt`、`geom_bbox_pt`（未加留白的几何范围）、图元数量、附加文字和 PNG 相对路径。坐标以旋转后的 MediaBox 左上角为原点，y 向下。每页的 `visible_bbox_pt` 记录可见裁剪框，可用来重放 PNG 裁切和叠图。

## 处理流程

1. **解析**：pdfplumber 提取线、矩形、曲线和文本行的页面坐标。
2. **图框识别**：从跨页边线和 CAD 导出的狭长图元推断内图框，排除外框及图框外的边距、分区字母和左侧签字栏。
3. **标题栏识别**：按右下区域的长横线和竖线识别密集网格。空白标题栏和明细表同样排除。
4. **文本行拆分**：pdfplumber 会把同一基线、相隔很远的标签合并成一行（如左右边距的 `A ... A`、截面箭头与视图标签），按字符间距拆开，避免切片被拉到整页宽。
5. **视图聚类**：把图元栅格化为 1 pt 占位图，膨胀 6 pt 后做连通域。内部小组件（孔、中心线）按包含关系并入所在视图。
6. **标注合并**：只含 `A-A`、`B-B`、`I`、`2:1` 之类标签的小组件并入最近的视图。
7. **文字归属**：尺寸文字吸附到最近的视图（25 pt 内）；参数说明单独成片；小块纯中文说明组件（技术要求）丢弃。
8. **导出**：几何 + 归属文字取并集，加固定留白，裁剪到内图框内，渲染 PNG；同时输出叠图。

## 可调参数

参数位于 `drawing_association/slicing/config.py`：

| 参数 | 默认 | 作用 |
| --- | --- | --- |
| `cell_pt` | `1.0` | 占位图分辨率（PDF 点/像素） |
| `dilation_pt` | `6.0` | 连通域膨胀半径，控制标注与轮廓的合并距离 |
| `merge_margin_pt` | `12.0` | 内部小组件并入视图的包含容差 |
| `text_attach_pt` | `25.0` | 文字吸附到视图的最大距离 |
| `padding_pt` | `8.0` | 切片留白 |
| `dpi` | `300` | PNG 分辨率 |

## 验证

```sh
python -m unittest discover -s tests/slicing -v
```

`tests/slicing/test_slice_drawing.py` 验证双视图与参数说明、旋转且带偏移裁剪框的 PNG、页码选择和坏文件隔离。目录内也覆盖包围盒、文本行拆分、图框与空白标题栏识别。基础测试仍可独立用 `python -m unittest discover -s tests -v` 运行。

## 已知限制

- 内图框依赖“跨页长直线”推断；缺少标准图框的 PDF 会退化到 1% 页边距。
- 标题栏假定位于右下角，并需要足够密的横竖网格。非常规标题栏还需用更多图纸验证。
- 相邻剖视（如 A-A 与 B-B）若尺寸线相互靠近，可能被合并为一张切片。如果必须逐视图拆分，需要增加基于空白间隙的二次切分。
- 技术要求识别依赖文字、块大小与字形范围。无文字层或排版特殊的说明块可能留下。
- 标签合并取最近视图，极端排版下可能把标签并入错误视图。
