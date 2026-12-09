<#
.SYNOPSIS
运行批量样图，按需准备项目的 Python 环境。
Run drawing cases and prepare the project's Python environment as needed.

.PARAMETER InputPath
样图 PDF 或样图目录，默认为仓库根目录下的 data。
A case PDF or input directory, defaulting to data under the repository root.

.PARAMETER OutputPath
本次运行的输出目录，默认为 outputs/cases。
Output directory for this run, defaulting to outputs/cases.

.PARAMETER BaselinePath
用于对比的上一次运行目录。省略时跳过基线对比。
Directory of a previous run for comparison. Omit to skip baseline comparison.

.PARAMETER OpenReport
运行成功后，用默认浏览器打开 HTML 报告。
Open the HTML report in the default browser after a successful run.
#>
param(
    [string]$InputPath = 'data',
    [string]$OutputPath = 'outputs/cases',
    [string]$BaselinePath,
    [switch]$OpenReport
)

$ErrorActionPreference = 'Stop'

# 从仓库根目录解析相对路径，并复用仓库内的 Python 环境。
# Resolve relative paths from the repository root and reuse its Python environment.
$repoRoot = Split-Path -Parent $PSScriptRoot
$projectPython = '.venv/Scripts/python.exe'
$requirementsFile = 'requirements.txt'
$installedRequirementsFile = '.venv/requirements-installed.txt'

Push-Location -LiteralPath $repoRoot
try {
    if (-not (Test-Path -LiteralPath $projectPython -PathType Leaf)) {
        & py -3 -m venv .venv
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    }

    # 安装成功后才记录依赖清单；首次运行或清单更改时才重新安装。
    # Record the requirements only after a successful install. Install on first run or when they change.
    if (-not (Test-Path -LiteralPath $installedRequirementsFile -PathType Leaf) -or
        (Get-Content -LiteralPath $requirementsFile -Raw) -cne
        (Get-Content -LiteralPath $installedRequirementsFile -Raw)) {
        & $projectPython -m pip --disable-pip-version-check install -r $requirementsFile
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        Copy-Item -LiteralPath $requirementsFile -Destination $installedRequirementsFile
    }

    # 样图发现、几何处理和报告生成统一交给 Python 入口。
    # Leave case discovery, geometry processing, and reporting to the Python entry point.
    $caseArguments = @('-m', 'scripts.run_cases', '--input', $InputPath, '--output', $OutputPath)
    if ($BaselinePath) {
        $caseArguments += @('--baseline', $BaselinePath)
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
