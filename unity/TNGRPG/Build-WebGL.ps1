param([string]$UnityEditorPath, [switch]$CopyToFrontend)
$ErrorActionPreference = 'Stop'
if (-not $UnityEditorPath) {
    $editors = @(Get-ChildItem "$env:ProgramFiles\Unity\Hub\Editor\6000.6.*\Editor\Unity.exe" -ErrorAction SilentlyContinue)
    if ($editors.Count -eq 0) { throw 'Unity 6.6 was not found. Supply -UnityEditorPath with the full Unity.exe path.' }
    $UnityEditorPath = ($editors | Sort-Object { [version]($_.Directory.Parent.Name -replace '[abfp]\d+$','') } -Descending | Select-Object -First 1).FullName
}
& (Join-Path $PSScriptRoot 'Prepare-UnityProject.ps1') -UnityEditorPath $UnityEditorPath
if (Test-Path (Join-Path $PSScriptRoot 'Temp\UnityLockfile')) { throw 'Close this project in Unity Editor before running the batch build.' }
$builds = Join-Path $PSScriptRoot 'Builds'
New-Item -ItemType Directory -Path $builds -Force | Out-Null
$log = Join-Path $builds 'unity-webgl-build.log'
$arguments = @('-batchmode','-quit','-projectPath',('"'+$PSScriptRoot+'"'),'-buildTarget','WebGL','-executeMethod','Tng.Rpg.Editor.RpgProjectTools.BuildWeb','-logFile',('"'+$log+'"'))
$started = Get-Date
$process = Start-Process -FilePath $UnityEditorPath -ArgumentList $arguments -Wait -PassThru
$web = Join-Path $builds 'WebGL'
$index = Get-Item (Join-Path $web 'index.html') -ErrorAction SilentlyContinue
if ($process.ExitCode -ne 0 -or -not $index -or $index.LastWriteTime -lt $started.AddSeconds(-5)) {
    throw "Unity did not produce a successful WebGL build. Read $log. Missing reviewed AI prefabs, animation setup, licensing or compiler errors must be resolved in the Editor."
}
$desktop = [Environment]::GetFolderPath('Desktop')
if (-not $desktop) { $desktop=$builds }
$archive = Join-Path $desktop ('TNG-RPG-WebGL-'+(Get-Date -Format 'yyyyMMdd-HHmmss')+'.zip')
Compress-Archive -Path (Join-Path $web '*') -DestinationPath $archive
if ($CopyToFrontend) {
    $repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
    $frontend = Join-Path $repo 'frontend'
    if (-not (Test-Path (Join-Path $frontend 'package.json'))) { throw 'The sibling frontend folder is missing; keep this project inside the extracted TNGOS source tree.' }
    $destination = Join-Path $frontend 'public\rpg-unity'
    New-Item -ItemType Directory -Path $destination -Force | Out-Null
    Copy-Item -Path (Join-Path $web '*') -Destination $destination -Recurse -Force
    Write-Host "Local Unity assets copied to $destination. Set VITE_RPG_UNITY_URL=/rpg-unity/index.html for the frontend build."
}
Write-Host "WebGL ZIP created on your Desktop: $archive"
Write-Host 'This command does not deploy to production. Keep logs private if they include account- or machine-specific diagnostics.'
