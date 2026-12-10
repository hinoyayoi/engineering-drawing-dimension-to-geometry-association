<#
.SYNOPSIS
在项目虚拟环境中运行指定的 Python 命令行入口。
Run the selected Python command-line entry point in the project virtual environment.

.PARAMETER Module
通过 python -m 调用的入口模块。
Entry-point module to invoke with python -m.

.PARAMETER InputPath
传给 Python 的样图 PDF 或样图目录路径。
Case PDF or input directory to pass to Python.

.PARAMETER OutputPath
报告和产物的输出目录路径。
Output directory for the reports and artifacts.

.PARAMETER BaselinePath
可选的几何基线目录路径。
Optional geometry baseline directory.

.PARAMETER ReferencePath
可选的单图 OCR 人工参考 JSON 路径。
Optional manual OCR reference JSON for one PDF.

.PARAMETER OcrDependencies
安装标注识别流程所需的依赖。
Install the dependencies required by annotation recognition.

.PARAMETER OpenReport
运行成功后，用默认浏览器打开 HTML 报告。
Open the HTML report in the default browser after a successful run.
#>
param(
    [string]$Module,
    [string]$InputPath,
    [string]$OutputPath,
    [string]$BaselinePath,
    [string]$ReferencePath,
    [switch]$OcrDependencies,
    [switch]$OpenReport
)

$ErrorActionPreference = 'Stop'

# 从仓库根目录解析相对路径，并复用仓库内的 Python 环境。
# Resolve relative paths from the repository root and reuse its Python environment.
$repoRoot = Join-Path $PSScriptRoot '../..'
$projectPython = '.venv/Scripts/python.exe'
$baseManifest = 'requirements/base.txt'
$baseMarker = '.venv/base-installed.txt'

Push-Location -LiteralPath $repoRoot
try {
    if (-not (Test-Path -LiteralPath $projectPython -PathType Leaf)) {
        & py -3 -m venv .venv
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    # OCR 引用基础清单，两份文件的内容变化都应触发依赖安装。
    # The OCR manifest includes the base manifest, so edits to either trigger installation.
    $manifest = $baseManifest
    $marker = $baseMarker
    $manifestContents = Get-Content -LiteralPath $baseManifest -Raw
    if ($OcrDependencies) {
        $manifest = 'requirements/ocr.txt'
        $marker = '.venv/ocr-installed.txt'
        $manifestContents += [Environment]::NewLine + (Get-Content -LiteralPath $manifest -Raw)
    }
    if (-not (Test-Path -LiteralPath $marker -PathType Leaf) -or
        (Get-Content -LiteralPath $marker -Raw) -cne $manifestContents) {
        & $projectPython -m pip --disable-pip-version-check install -r $manifest
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Copy-Item -LiteralPath $baseManifest -Destination $baseMarker
        if ($OcrDependencies) {
            Set-Content -LiteralPath $marker -Value $manifestContents -Encoding UTF8 -NoNewline
        }
    }

    # 将业务处理和退出状态交给 Python 入口。
    # Keep workflow behavior and status codes in the Python entry point.
    $caseArguments = @('-m', $Module, '--input', $InputPath, '--output', $OutputPath)
    if ($BaselinePath) {
        $caseArguments += @('--baseline', $BaselinePath)
    }
    if ($ReferencePath) {
        $caseArguments += @('--reference', $ReferencePath)
    }
    & $projectPython @caseArguments
    $caseExitCode = $LASTEXITCODE
    if ($OpenReport -and $caseExitCode -eq 0) {
        Invoke-Item -LiteralPath (Join-Path $OutputPath 'report.html')
    }
    exit $caseExitCode
} finally {
    Pop-Location
}
