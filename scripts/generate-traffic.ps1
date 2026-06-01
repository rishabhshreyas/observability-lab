param(
  [ValidateSet("normal", "slow", "fail", "random")]
  [string] $Mode = "normal",
  [int] $Count = 10,
  [int] $DelayMs = 250,
  [string] $BaseUrl = "http://localhost:8080"
)

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Net.Http
$client = [System.Net.Http.HttpClient]::new()
$client.Timeout = [TimeSpan]::FromSeconds(15)

for ($i = 1; $i -le $Count; $i++) {
  $body = @{ mode = $Mode } | ConvertTo-Json -Compress
  $content = [System.Net.Http.StringContent]::new($body, [System.Text.Encoding]::UTF8, "application/json")
  $response = $client.PostAsync("$BaseUrl/checkout", $content).GetAwaiter().GetResult()
  $traceValues = [System.Collections.Generic.IEnumerable[string]] $null
  $trace = ""
  if ($response.Headers.TryGetValues("x-trace-id", [ref] $traceValues)) {
    $trace = ($traceValues | Select-Object -First 1)
  }
  Write-Host "[$i/$Count] $Mode -> HTTP $([int] $response.StatusCode) trace=$trace"
  $response.Dispose()
  $content.Dispose()
  Start-Sleep -Milliseconds $DelayMs
}

$client.Dispose()
