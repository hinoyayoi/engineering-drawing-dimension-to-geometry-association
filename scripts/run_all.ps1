<#
.SYNOPSIS
运行线段编号和标注识别，生成统一报告。
Number line segments, recognize annotations, and generate a combined report.

.PARAMETER InputPath
样图 PDF 或样图目录，默认为仓库根目录下的 data。
A case PDF or input directory, defaulting to data under the repository root.

.PARAMETER OutputPath
统一报告输出目录，默认为 outputs/all。
Combined report directory, defaulting to outputs/all.

.PARAMETER BaselinePath
用于比较的上一次几何运行目录。省略时跳过基线对比。
Directory of a previous geometry run. Omit to skip baseline comparison.

.PARAMETER ReferencePath
单图标注的人工参考 JSON 路径。省略时跳过对照验收。
Manual annotation reference JSON for one PDF. Omit to skip evaluation.

.PARAMETER OpenReport
运行成功后，用默认浏览器打开 HTML 报告。
Open the HTML report in the default browser after a successful run.
#>
[CmdletBinding()]
param(
    [string]$InputPath = 'data',
    [string]$OutputPath = 'outputs/all',
    [string]$BaselinePath,
    [string]$ReferencePath,
    [switch]$OpenReport
)

# 将全流程参数交给共用的 Python 启动脚本。
# Pass combined workflow arguments to the shared Python launcher.
$launch = @{
    Module = 'scripts.run_all'
    InputPath = $InputPath
    OutputPath = $OutputPath
    BaselinePath = $BaselinePath
    ReferencePath = $ReferencePath
    OcrDependencies = $true
    OpenReport = $OpenReport
}
& (Join-Path $PSScriptRoot 'powershell/run_python.ps1') @launch
exit $LASTEXITCODE
