# Memex 可复现性能基准（只读本机 API，不上传任何内容）
# 用法：powershell -ExecutionPolicy Bypass -File .\bench.ps1 [-Query "报价单"] [-Runs 20] [-BaseUrl "http://127.0.0.1:8765"]
param(
  [string]$Query = '报价单',
  [int]$Runs = 20,
  [int]$Warmup = 3,
  [string]$BaseUrl = 'http://127.0.0.1:8765'
)

$ErrorActionPreference = 'Stop'
$headers = @{ 'Sec-Fetch-Site' = 'same-origin' }

function Get-Json($path) {
  Invoke-RestMethod -Uri ($BaseUrl + $path) -Headers $headers -TimeoutSec 20
}

function Measure-Api([string]$path, [int]$n) {
  for ($i = 0; $i -lt $Warmup; $i++) { try { Get-Json $path | Out-Null } catch {} }
  $t = New-Object System.Collections.Generic.List[double]
  for ($i = 0; $i -lt $n; $i++) {
    $sw = [Diagnostics.Stopwatch]::StartNew()
    try { Get-Json $path | Out-Null } catch {}
    $sw.Stop()
    $t.Add($sw.Elapsed.TotalMilliseconds)
  }
  $s = $t | Sort-Object
  [pscustomobject]@{
    median = [math]::Round($s[[int]($n / 2)], 1)
    p95    = [math]::Round($s[[math]::Max(0, [int][math]::Ceiling($n * 0.95) - 1)], 1)
    min    = [math]::Round($s[0], 1)
    max    = [math]::Round($s[-1], 1)
    n      = $n
  }
}

$ping = Get-Json '/api/ping'
$stats = Get-Json '/api/stats'
$perf = Get-Json '/api/perf'
$q = [uri]::EscapeDataString($Query)

Write-Host ("Memex {0}  {1}" -f $ping.ver, $ping.build_date)
Write-Host ("files={0} docs={1} memory={2} MB" -f $stats.files, $stats.docs, [math]::Round($perf.mem.proc_mb, 1))
Write-Host ''

$rows = @()
$rows += [pscustomobject]@{ scene = 'file-name'; query = $Query; result = (Measure-Api "/api/files?q=$q&n=200&s=rel" $Runs) }
$rows += [pscustomobject]@{ scene = 'body'; query = $Query; result = (Measure-Api "/api?q=$q" $Runs) }
$rows += [pscustomobject]@{ scene = 'file-name-ascii'; query = 'pdf'; result = (Measure-Api '/api/files?q=pdf&n=200&s=rel' $Runs) }

$rows | ForEach-Object {
  [pscustomobject]@{
    scene  = $_.scene
    query  = $_.query
    median = $_.result.median
    p95    = $_.result.p95
    min    = $_.result.min
    max    = $_.result.max
  }
} | Format-Table -AutoSize

Write-Host '口径：本机 HTTP API，含 SQLite 查询与 JSON 序列化，不含界面渲染；每组先预热后计时。'
