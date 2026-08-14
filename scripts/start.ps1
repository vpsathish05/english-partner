<#
    Launcher. Checks prerequisites before starting, because the two most
    common failures - Ollama not running and ffmpeg not on PATH - produce
    confusing errors deep in the request path.

        powershell -ExecutionPolicy Bypass -File scripts\start.ps1
#>

[CmdletBinding()]
param([switch]$SkipChecks)

$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

function Test-Prereq {
    param([string]$Name, [scriptblock]$Check, [string]$Fix)
    Write-Host -NoNewline ("  {0,-22}" -f $Name)
    try {
        if (& $Check) { Write-Host "OK" -ForegroundColor Green; return $true }
    } catch { }
    Write-Host "FAIL" -ForegroundColor Red
    Write-Host "      $Fix" -ForegroundColor Yellow
    return $false
}

if (-not $SkipChecks) {
    Write-Host "`nPrerequisites" -ForegroundColor Cyan
    $ok = $true

    $ok = (Test-Prereq 'ollama running' {
        $r = Invoke-WebRequest 'http://localhost:11434/api/tags' -TimeoutSec 3 -UseBasicParsing
        $r.StatusCode -eq 200
    } 'Start it: ollama serve') -and $ok

    $ok = (Test-Prereq 'ffmpeg on PATH' {
        $null = Get-Command ffmpeg -ErrorAction Stop; $true
    } 'Install: winget install Gyan.FFmpeg  (then reopen the terminal)') -and $ok

    $ok = (Test-Prereq '.env present' {
        Test-Path (Join-Path $root '.env')
    } 'Run: copy .env.example .env   then fill it in') -and $ok

    $ok = (Test-Prereq 'GPU visible' {
        $null = Get-Command nvidia-smi -ErrorAction Stop; $true
    } 'No nvidia-smi. Set WHISPER_DEVICE=cpu in .env (slower).') -and $ok

    if (-not $ok) {
        Write-Host "`nFix the above, then re-run. Use -SkipChecks to bypass.`n" -ForegroundColor Red
        exit 1
    }

    # VRAM headroom note: the 8GB budget assumes llama3.1:8b (~5GB) plus
    # whisper medium/int8 (~1.5GB), sequenced. See docs/05-voice-pipeline.md.
    try {
        $used = (nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) -as [int]
        $total = (nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits) -as [int]
        Write-Host "`n  VRAM in use: ${used} MiB of ${total} MiB" -ForegroundColor DarkGray
        if ($total -lt 9000 -and $used -gt 2000) {
            Write-Host "  Warning: something already holds VRAM. Close it, or expect OOM." -ForegroundColor Yellow
        }
    } catch { }
}

Write-Host "`nStarting on http://127.0.0.1:8000  (Ctrl+C to stop)`n" -ForegroundColor Cyan

# 127.0.0.1 only - the dashboard is unauthenticated. See docs/07-security.md.
if (Get-Command uv -ErrorAction SilentlyContinue) {
    uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
} else {
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
}
