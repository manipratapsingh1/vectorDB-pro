# Test /status endpoint performance
$times = @()
Write-Host "Testing /status endpoint performance..."
for ($i = 1; $i -le 5; $i++) {
    $start = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:8080/status" -TimeoutSec 10
        $elapsed = $start.ElapsedMilliseconds
        $times += $elapsed
        Write-Host "Request $i : ${elapsed}ms"
    } catch {
        Write-Host "Request $i : Error - $($_.Exception.Message)"
    }
}

if ($times.Count -gt 0) {
    $avg = ($times | Measure-Object -Average).Average
    Write-Host "`nAverage response time: $([math]::Round($avg, 2))ms"
    if ($avg -lt 100) {
        Write-Host "✓ Performance optimization successful!"
    } else {
        Write-Host "✗ Still slow"
    }
}
