param([string]$UnityEditorPath)
$ErrorActionPreference = 'Stop'
if (-not $UnityEditorPath) {
  $editors = @(Get-ChildItem "$env:ProgramFiles\Unity\Hub\Editor\6000.6.*\Editor\Unity.exe" -ErrorAction SilentlyContinue)
  if ($editors.Count -eq 0) { throw 'Unity 6.6 was not found in the usual Hub folder. Run again with -UnityEditorPath pointing to your Unity.exe.' }
  $UnityEditorPath = ($editors | Sort-Object { [version]($_.Directory.Parent.Name -replace '[abfp]\d+$','') } -Descending | Select-Object -First 1).FullName
}
if (-not (Test-Path $UnityEditorPath -PathType Leaf)) { throw 'Unity.exe path does not exist.' }
$editorFolder = Split-Path (Split-Path $UnityEditorPath -Parent) -Parent
$version = Split-Path $editorFolder -Leaf
if ($version -notmatch '^6000\.6\.\d+[abfp]\d+$') { throw 'This setup targets your reported Unity 6.6 installation (6000.6.x). Select that Editor in Unity Hub.' }
Set-Content -Path (Join-Path $PSScriptRoot 'ProjectSettings\ProjectVersion.txt') -Value "m_EditorVersion: $version" -Encoding ascii
Write-Host "Project prepared for Unity $version."
Write-Host "Unity Hub > Projects > Add project from disk > $PSScriptRoot"
Write-Host 'Then use Tools > TNG RPG > 1. Create connected game scene.'
