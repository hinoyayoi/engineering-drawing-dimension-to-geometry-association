<#
.SYNOPSIS
运行样图的线段编号和几何基线验证。
Number line segments and validate drawing cases against a geometry baseline.

.PARAMETER InputPath
样图 PDF 或样图目录，默认为仓库根目录下的 data。
A case PDF or input directory, defaulting to data under the repository root.

.PARAMETER OutputPath
几何报告输出目录，默认为 outputs/cases。
Geometry report directory, defaulting to outputs/cases.

.PARAMETER BaselinePath
用于比较的上一次几何运行目录。省略时跳过基线对比。
Directory of a previous geometry run. Omit to skip baseline comparison.

.PARAMETER OpenReport
运行成功后，用默认浏览器打开 HTML 报告。
Open the HTML report in the default browser after a successful run.
#>
[CmdletBinding()]
param(
    [string]$InputPath = 'data',
    [string]$OutputPath,
    [string]$BaselinePath,
    [switch]$OpenReport
)

if (-not $OutputPath) {
    $OutputPath = 'outputs/cases'
}

# 将几何参数交给共用的 Python 启动脚本。
# Pass geometry arguments to the shared Python launcher.
$launch = @{
    Module = 'scripts.run_cases'
    InputPath = $InputPath
    OutputPath = $OutputPath
    BaselinePath = $BaselinePath
    OpenReport = $OpenReport
}
& (Join-Path $PSScriptRoot 'powershell/run_python.ps1') @launch
exit $LASTEXITCODE
