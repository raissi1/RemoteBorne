$ErrorActionPreference = "Stop"

$root = $PSScriptRoot
$distRoot = Join-Path $root "dist"
$distApp = Join-Path $distRoot "RBM"

Set-Location $root

Write-Host "== RBM build start ==" -ForegroundColor Cyan

# Prefer the project environment even when the caller forgot to activate it.
$buildPython = Join-Path $root ".venv-build\Scripts\python.exe"
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if ($env:RBM_PYTHON) {
    $python = $env:RBM_PYTHON
} elseif (Test-Path $buildPython) {
    $python = $buildPython
} elseif (Test-Path $venvPython) {
    $python = $venvPython
} else {
    & py -3.12 -m venv (Join-Path $root ".venv-build")
    if ($LASTEXITCODE -ne 0) { throw "Install Python 3.12 first: py install 3.12" }
    $python = $buildPython
}
Write-Host "Python: $python"
& $python -c "import sys; sys.exit(0 if (3, 10) <= sys.version_info[:2] < (3, 15) else 1)"
if ($LASTEXITCODE -ne 0) {
    throw "Use Python 3.10-3.14 (recommended: 3.12) in .venv. This Python version is unsupported for this build."
}
& $python -c "import PyInstaller, ttkbootstrap, reportlab, paramiko, zeroconf"
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing build dependencies..." -ForegroundColor Cyan
    & $python -m pip install -r (Join-Path $root "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Build dependency installation failed." }
}
& $python -B scripts/pre_commit_quality_gate.py
if ($LASTEXITCODE -ne 0) {
    throw "Quality gate failed. Build stopped; the previous portable version is unchanged."
}

# Query the actual interpreter rather than guessing Tcl/Tk paths from Python's location.
$tkJson = & $python (Join-Path $root "src\tk_runtime.py")
if ($LASTEXITCODE -ne 0) {
    throw "Python cannot initialize Tcl/Tk. Repair Python 3.12 before building; previous portable version is unchanged."
}
$tkRuntime = ($tkJson -join "`n") | ConvertFrom-Json

# Build and verify in staging; preserve the previous portable version on error.
$finalApp = $distApp
$distStage = Join-Path $distRoot ".rbm-staging"
if (Test-Path $distStage) { Remove-Item $distStage -Recurse -Force }
$distApp = Join-Path $distStage "RBM"
$iconPath = Join-Path $root "BorneCommander.ico"
$simulatorFile = Join-Path $root "tools\simulator\rbm_local_evse_simulator.py"

& $python -m PyInstaller --clean --noconfirm --paths=src --distpath $distStage --specpath $distStage --name RBM --noconsole --icon $iconPath --add-data "$($tkRuntime.tcl_dir);_tcl_data" --add-data "$($tkRuntime.tk_dir);_tk_data" --hidden-import=tk_runtime --add-data "$iconPath;." --add-data "$simulatorFile;tools\simulator" --collect-all ttkbootstrap --collect-all reportlab --collect-all paramiko --collect-all zeroconf --hidden-import=network_discovery --hidden-import=network_tools_ui --hidden-import=file_review --hidden-import=PIL._tkinter_finder --hidden-import=machines_ui --hidden-import=machine_profiles --hidden-import=runtime_paths --hidden-import=diagnostic_capture --hidden-import=debug_logs --hidden-import=energy_manager --hidden-import=gridcodes_migrator --hidden-import=gridcodes_migration_ui --hidden-import=network_config --hidden-import=plink_backend --hidden-import=setpoint_validation --hidden-import=ssh_manager --hidden-import=test_sequence src/RemoteBorneManager.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed. Build stopped; the previous portable version is unchanged."
}
if (!(Test-Path (Join-Path $distApp "RBM.exe"))) {
    throw "PyInstaller did not produce RBM.exe. No runtime files were copied."
}

Write-Host "Copying runtime folders..." -ForegroundColor Cyan
$configTarget = Join-Path $distApp "config"
New-Item -ItemType Directory -Path $configTarget -Force | Out-Null
Copy-Item "src\config\config.example.ini" $configTarget -Force
Copy-Item "config\machines.example.ini" $configTarget -Force

# Include the user's saved machines by default. Prefer the project configuration;
# if profiles were edited in the portable app, preserve those on the next build.
$machinesSource = Join-Path $root "config\machines.ini"
if (!(Test-Path $machinesSource -PathType Leaf)) {
    $machinesSource = Join-Path $finalApp "config\machines.ini"
}
$machinesTarget = Join-Path $configTarget "machines.ini"
if (Test-Path $machinesSource -PathType Leaf) {
    Copy-Item -LiteralPath $machinesSource -Destination $machinesTarget -Force
    if ((Get-FileHash -LiteralPath $machinesSource).Hash -ne (Get-FileHash -LiteralPath $machinesTarget).Hash) {
        throw "machines.ini copy verification failed. Previous portable version is unchanged."
    }
    Write-Host "Saved machine profiles included (including stored passwords)."
} else {
    # Do not turn the example addresses/passwords into real connection profiles.
    [System.IO.File]::WriteAllText($machinesTarget, "; Add your machines from the Machines toolbar.`r`n")
    Write-Host "Created empty config\machines.ini; add profiles from the app."
}
& $python -c "import sys; sys.path.insert(0, 'src'); from machine_profiles import ProfileStore; ProfileStore(sys.argv[1]).load()" $machinesTarget
if ($LASTEXITCODE -ne 0) {
    throw "Invalid machines.ini. Build stopped; the previous portable version is unchanged."
}
Copy-Item "BorneCommander.ico" $distApp -Force
New-Item -ItemType Directory -Path "$distApp\documents" -Force | Out-Null
foreach ($language in @("FR", "EN")) {
    $sourceFolder = Join-Path "src\documents" $language
    $targetFolder = Join-Path "$distApp\documents" $language
    $releaseDocuments = Get-ChildItem $sourceFolder -Filter "RBM_V18_*.docx" -File

    if ($releaseDocuments.Count -ne 2) {
        throw "Expected the two V18 delivery documents in $sourceFolder; found $($releaseDocuments.Count)."
    }

    New-Item -ItemType Directory -Path $targetFolder -Force | Out-Null
    Copy-Item $releaseDocuments.FullName $targetFolder -Force
}
Copy-Item "src\tools" $distApp -Recurse -Force
# `src\tools` replaces the tools folder created by PyInstaller. Restore the
# bundled simulator afterwards so the executable can start it at runtime.
$simulatorSource = Join-Path $root "tools\simulator"
$simulatorTarget = Join-Path $distApp "tools\simulator"
if (!(Test-Path (Join-Path $simulatorSource "rbm_local_evse_simulator.py"))) {
    throw "Simulator source is missing: $simulatorSource"
}
New-Item -ItemType Directory -Path $simulatorTarget -Force | Out-Null
Copy-Item (Join-Path $simulatorSource "rbm_local_evse_simulator.py") $simulatorTarget -Force
Copy-Item "src\imgs" $distApp -Recurse -Force


Write-Host ""
Write-Host "== Verification ==" -ForegroundColor Cyan

$checks = @(
    "RBM.exe",
    "_internal\_tcl_data\init.tcl",
    "_internal\_tk_data\tk.tcl",
    "_internal\_tk_data\ttk\ttk.tcl",
    "config\config.example.ini",
    "config\machines.example.ini",
    "config\machines.ini",
    "tools\plink.exe",
    "tools\pscp.exe",
    "tools\simulator\rbm_local_evse_simulator.py"
)

$missingChecks = @()
foreach ($item in $checks) {
    $full = Join-Path $distApp $item
    if (Test-Path $full) {
        Write-Host "[OK] $item" -ForegroundColor Green
    } else {
        Write-Host "[MISSING] $item" -ForegroundColor Red
        $missingChecks += $item
    }
}
if ($missingChecks.Count -gt 0) {
    throw "Build output is incomplete: $($missingChecks -join ', ')"
}

# Exercise the packaged Tcl/Tk itself; a developer PC must not hide missing files.
$tkReport = Join-Path $distStage "tk-runtime-check.json"
$tkProbe = Start-Process -FilePath (Join-Path $distApp "RBM.exe") -ArgumentList @("--check-tk-runtime", ('"{0}"' -f $tkReport)) -PassThru
if (!$tkProbe.WaitForExit(30000)) {
    $tkProbe.Kill()
    throw "Portable Tk startup check timed out. Previous portable version is unchanged."
}
if ($tkProbe.ExitCode -ne 0 -or !(Test-Path $tkReport)) {
    throw "Portable Tk startup check failed. See $tkReport. Previous portable version is unchanged."
}
$tkResult = Get-Content -LiteralPath $tkReport -Raw | ConvertFrom-Json
if (!$tkResult.success) {
    throw "Portable Tk startup check failed: $($tkResult.error)"
}
Write-Host "[OK] Packaged Tcl/Tk startup" -ForegroundColor Green
Remove-Item -LiteralPath $tkReport

$docCount = 0
if (Test-Path (Join-Path $distApp "documents")) {
    $docCount = (Get-ChildItem (Join-Path $distApp "documents") -Recurse -File | Measure-Object).Count
}
Write-Host "Documents copied: $docCount"
if ($docCount -ne 4) {
    throw "Expected 4 V18 delivery documents in the package; found $docCount."
}
Write-Host "Configuration templates and config\machines.ini included in the portable folder."

$imgCount = 0
if (Test-Path (Join-Path $distApp "imgs")) {
    $imgCount = (Get-ChildItem (Join-Path $distApp "imgs") -Recurse -File | Measure-Object).Count
}
Write-Host "Images copied: $imgCount"

Write-Host ""
if (Test-Path $finalApp) {
    $backup = "$finalApp-backup-$(Get-Date -Format 'yyyyMMdd-HHmmss-fff')"
    Move-Item $finalApp $backup
    Write-Host "Previous portable version preserved: $backup"
}
Move-Item $distApp $finalApp
Remove-Item $distStage -Recurse -Force
$distApp = $finalApp
Write-Host "RBM build completed successfully." -ForegroundColor Green
Write-Host "Output: $distApp" -ForegroundColor Green
