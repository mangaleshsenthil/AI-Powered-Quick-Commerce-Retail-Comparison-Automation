$ErrorActionPreference = "Stop"

$root = Resolve-Path (Join-Path $PSScriptRoot "..")

function Start-AppProcess {
    param(
        [string] $FileName,
        [string] $Arguments,
        [string] $WorkingDirectory
    )

    $info = [System.Diagnostics.ProcessStartInfo]::new()
    $info.FileName = $FileName
    $info.Arguments = $Arguments
    $info.WorkingDirectory = $WorkingDirectory
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    [void][System.Diagnostics.Process]::Start($info)
}

Start-AppProcess -FileName "powershell" -Arguments "-NoProfile -ExecutionPolicy Bypass -File `"$root\scripts\start_backend.ps1`"" -WorkingDirectory $root
Start-AppProcess -FileName "powershell" -Arguments "-NoProfile -ExecutionPolicy Bypass -File `"$root\scripts\start_frontend.ps1`"" -WorkingDirectory "$root\frontend"

Write-Host "Backend:  http://127.0.0.1:8000"
Write-Host "Frontend: http://127.0.0.1:3000"
