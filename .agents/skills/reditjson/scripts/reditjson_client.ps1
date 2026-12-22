param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('preflight', 'start', 'request')]
    [string]$Action,
    [string]$RepoRoot = '.',
    [ValidateSet('direct', 'plan', 'child_plan', 'batch', 'rbench')]
    [string]$ExecutionKind,
    [string]$FullRunId,
    [string]$RunFolder,
    [string]$WorktreeNamespace,
    [string]$PythonExecutable,
    [string]$EndpointFile,
    [string]$OwnerToken,
    [string]$RequestFile
)

$ErrorActionPreference = 'Stop'

function Resolve-ConfiguredPython {
    param([string]$Root, [string]$Explicit)
    $candidate = $Explicit
    if (-not $candidate) {
        $candidate = $env:CODEX_WORKSPACE_PYTHON
    }
    if (-not $candidate) {
        $configPath = Join-Path $Root '.codex/python-runtime.json'
        if (Test-Path -LiteralPath $configPath) {
            $candidate = (Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json).python_executable
        }
    }
    if (-not $candidate) {
        throw 'No explicit compatible Python runtime is configured. Supply -PythonExecutable, CODEX_WORKSPACE_PYTHON, or .codex/python-runtime.json.'
    }
    $resolved = (Resolve-Path -LiteralPath $candidate).Path
    if (-not (Test-Path -LiteralPath $resolved -PathType Leaf)) {
        throw "Configured Python executable is not a file: $resolved"
    }
    return $resolved
}

function New-OwnerToken {
    $bytes = [byte[]]::new(32)
    [System.Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
}

function Send-WorkerRequest {
    param([object]$Endpoint, [hashtable]$Request)
    $client = [System.Net.Sockets.TcpClient]::new()
    try {
        $client.Connect([string]$Endpoint.host, [int]$Endpoint.port)
        $stream = $client.GetStream()
        $writer = [System.IO.StreamWriter]::new($stream, [System.Text.UTF8Encoding]::new($false), 4096, $true)
        $reader = [System.IO.StreamReader]::new($stream, [System.Text.UTF8Encoding]::new($false), $false, 4096, $true)
        try {
            $writer.WriteLine(($Request | ConvertTo-Json -Depth 100 -Compress))
            $writer.Flush()
            return ($reader.ReadLine() | ConvertFrom-Json)
        }
        finally {
            $reader.Dispose()
            $writer.Dispose()
        }
    }
    finally {
        $client.Dispose()
    }
}

$root = (Resolve-Path -LiteralPath $RepoRoot).Path

if ($Action -in @('preflight', 'start')) {
    foreach ($required in @('ExecutionKind', 'FullRunId', 'RunFolder', 'WorktreeNamespace')) {
        if (-not (Get-Variable -Name $required -ValueOnly)) {
            throw "-$required is required for $Action"
        }
    }
    $python = Resolve-ConfiguredPython -Root $root -Explicit $PythonExecutable
    $workerScript = Join-Path $root '.agents/skills/reditjson/scripts/reditjson_worker.py'
    if ($Action -eq 'preflight') {
        $arguments = @(
            $workerScript, 'preflight',
            '--repo-root', $root,
            '--execution-kind', $ExecutionKind,
            '--full-run-id', $FullRunId,
            '--run-folder', $RunFolder,
            '--worktree-namespace', $WorktreeNamespace,
            '--python-executable', $python
        )
        $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
        $startInfo.FileName = $python
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $true
        $startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden
        $startInfo.RedirectStandardOutput = $true
        $startInfo.RedirectStandardError = $true
        foreach ($argument in $arguments) {
            [void]$startInfo.ArgumentList.Add($argument)
        }
        $process = [System.Diagnostics.Process]::Start($startInfo)
        $stdout = $process.StandardOutput.ReadToEnd().Trim()
        $stderr = $process.StandardError.ReadToEnd().Trim()
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) {
            if (-not $stderr) {
                $stderr = 'no diagnostic was emitted'
            }
            throw "Reditjson runtime preflight failed with code $($process.ExitCode): $stderr"
        }
        if (-not $stdout) {
            throw 'Reditjson runtime preflight emitted no result'
        }
        $stdout
        exit 0
    }
    $token = New-OwnerToken
    $arguments = @(
        $workerScript, 'serve',
        '--repo-root', $root,
        '--execution-kind', $ExecutionKind,
        '--full-run-id', $FullRunId,
        '--run-folder', $RunFolder,
        '--worktree-namespace', $WorktreeNamespace,
        '--python-executable', $python
    )
    $startInfo = [System.Diagnostics.ProcessStartInfo]::new()
    $startInfo.FileName = $python
    $startInfo.UseShellExecute = $false
    $startInfo.CreateNoWindow = $true
    $startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Hidden
    $startInfo.RedirectStandardError = $true
    foreach ($argument in $arguments) {
        [void]$startInfo.ArgumentList.Add($argument)
    }
    $startInfo.Environment['REDITJSON_OWNER_TOKEN'] = $token
    $process = [System.Diagnostics.Process]::Start($startInfo)
    $shortIdBytes = [System.Security.Cryptography.SHA256]::HashData([System.Text.Encoding]::UTF8.GetBytes($FullRunId))
    $shortId = ([Convert]::ToHexString($shortIdBytes)).ToLowerInvariant().Substring(0, 16)
    $endpointPath = Join-Path $root ".runtime/tmp/reditjson/workers/$shortId/endpoint.json"
    $deadline = [DateTime]::UtcNow.AddSeconds(15)
    while (-not (Test-Path -LiteralPath $endpointPath)) {
        if ($process.HasExited) {
            $diagnostic = $process.StandardError.ReadToEnd().Trim()
            if (-not $diagnostic) {
                $diagnostic = "no diagnostic was emitted"
            }
            throw "Resident worker exited during startup with code $($process.ExitCode): $diagnostic"
        }
        if ([DateTime]::UtcNow -ge $deadline) {
            throw 'Timed out waiting for resident worker endpoint'
        }
        Start-Sleep -Milliseconds 50
    }
    [ordered]@{
        endpoint_file = $endpointPath
        owner_token = $token
        pid = $process.Id
        python_executable = $python
    } | ConvertTo-Json -Compress
    exit 0
}

foreach ($requiredValue in @($EndpointFile, $OwnerToken, $RequestFile)) {
    if (-not $requiredValue) {
        throw '-EndpointFile, -OwnerToken, and -RequestFile are required for request'
    }
}
$endpoint = Get-Content -Raw -LiteralPath $EndpointFile | ConvertFrom-Json
$request = Get-Content -Raw -LiteralPath $RequestFile | ConvertFrom-Json -AsHashtable
$request.version = 2
$request.owner_token = $OwnerToken
$response = Send-WorkerRequest -Endpoint $endpoint -Request $request
$response | ConvertTo-Json -Depth 100 -Compress
if (-not $response.ok) { exit 2 }
