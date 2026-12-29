# Create Desktop and Start Menu shortcuts for PVSE Studio that launch the app with its icon.
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$Icon = Join-Path $Root "pvse-studio\src\renderer\assets\icon.ico"
$Launcher = Join-Path $PSScriptRoot "start-local.ps1"
if (-not (Test-Path $Icon)) { throw "App icon not found: $Icon" }
if (-not (Test-Path $Launcher)) { throw "Launcher not found: $Launcher" }

$Shell = New-Object -ComObject WScript.Shell
$Targets = @(
  (Join-Path ([Environment]::GetFolderPath("Desktop")) "PVSE Studio.lnk"),
  (Join-Path ([Environment]::GetFolderPath("Programs")) "PVSE Studio.lnk")
)
foreach ($Path in $Targets) {
  $Shortcut = $Shell.CreateShortcut($Path)
  $Shortcut.TargetPath = "powershell.exe"
  $Shortcut.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$Launcher`" -Desktop"
  $Shortcut.WorkingDirectory = $Root
  $Shortcut.IconLocation = "$Icon,0"
  $Shortcut.Description = "PVSE Studio - AI video production"
  $Shortcut.Save()
  Write-Host "Created shortcut: $Path"
}
