# Weekly local runner for the multi-source scholarship tracker.
# Runs from this machine (sites serve full results to residential IPs). Each
# tier only writes valid data, so we always commit whatever changed, then
# report a failure if the primary tier was degraded. Logs to weekly_run.log.
#
# Laptop notes (Dec 2026): a full run takes ~30-40 min. The script keeps the PC
# from idle-sleeping while it runs (closing the lid still sleeps it), and Python
# runs unbuffered so a killed run still leaves a readable log.

$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repo
$log = Join-Path $repo 'weekly_run.log'
$env:PYTHONUTF8 = '1'          # UTF-8 log output instead of the console code page

# Run a native command with stdout+stderr appended to the log as plain bytes
# (PowerShell 5.1's *>> would write UTF-16 and wrap stderr lines as errors).
function Invoke-Logged([string]$cmd) {
    cmd /c "$cmd >> `"$log`" 2>&1"
    return $LASTEXITCODE
}
function Write-Log([string]$msg) { $msg | Out-File -FilePath $log -Append -Encoding utf8 }

# Keep the system awake for the duration of the run (ES_CONTINUOUS | ES_SYSTEM_REQUIRED).
Add-Type -Namespace Win32 -Name Power -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);
'@
[void][Win32.Power]::SetThreadExecutionState([uint32]'0x80000001')

try {
    Write-Log "=== Run $(Get-Date -Format s) ==="

    $runCode = Invoke-Logged 'python -u run.py'
    Write-Log "run.py exit code $runCode at $(Get-Date -Format s)"

    # Regenerate the local HTML reports (incl. the combined scholarships_report.html)
    # so they stay current for viewing. They are gitignored, so not committed.
    [void](Invoke-Logged 'python -u report.py')

    # Commit + push whatever data changed (valid data only is ever written).
    git config merge.ours.driver true
    git add data/
    git diff --staged --quiet
    if ($LASTEXITCODE -ne 0) {
        [void](Invoke-Logged "git commit -m `"Weekly scholarship update (local $(Get-Date -Format yyyy-MM-dd))`"")
        $pushed = $false
        for ($i = 1; $i -le 3; $i++) {
            if ((Invoke-Logged 'git push') -eq 0) { $pushed = $true; break }
            Write-Log "Push rejected; integrating remote changes (attempt $i)..."
            [void](Invoke-Logged 'git fetch origin main')
            [void](Invoke-Logged 'git merge --no-edit origin/main')
        }
        if ($pushed) { Write-Log 'Pushed update.' } else { Write-Log 'Could not push after retries.' }
    } else {
        Write-Log 'No data changes; nothing to push.'
    }
}
finally {
    [void][Win32.Power]::SetThreadExecutionState([uint32]'0x80000000')   # allow sleep again
}

if ($runCode -ne 0) {
    Write-Log "Run reported a primary-tier failure (exit $runCode); any valid data was committed."
    exit 1
}
