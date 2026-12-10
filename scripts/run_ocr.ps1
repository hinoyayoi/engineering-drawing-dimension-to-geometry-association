<#
.SYNOPSIS
运行样图的标注识别和人工参考验收。
Recognize drawing annotations and evaluate them against a manual reference.

.PARAMETER InputPath
样图 PDF 或样图目录，默认为仓库根目录下的 data。
A case PDF or input directory, defaulting to data under the repository root.

.PARAMETER OutputPath
OCR 报告输出目录，默认为 outputs/annotation-ocr。
OCR report directory, defaulting to outputs/annotation-ocr.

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
    [string]$OutputPath = 'outputs/annotation-ocr',
    [string]$ReferencePath,
    [switch]$OpenReport
)

# 将 OCR 参数交给共用的 Python 启动脚本。
# Pass OCR arguments to the shared Python launcher.
$launch = @{
    Module = 'scripts.run_ocr'
    InputPath = $InputPath
    OutputPath = $OutputPath
    ReferencePath = $ReferencePath
    OcrDependencies = $true
    OpenReport = $OpenReport
}
& (Join-Path $PSScriptRoot 'powershell/run_python.ps1') @launch
exit $LASTEXITCODE
