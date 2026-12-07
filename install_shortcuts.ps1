$ErrorActionPreference = 'Stop'
$projectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$exePath = Join-Path $projectDir 'dist\SoundcorePC.exe'
$icoPath = Join-Path $projectDir 'app\assets\soundcore_pc.ico'

if (-not (Test-Path -LiteralPath $exePath)) {
    throw "SoundcorePC.exe not found at $exePath"
}

$tmpLnk = Join-Path $env:TEMP 'Soundcore_PC_tmp.lnk'
$wsh = New-Object -ComObject WScript.Shell
$sc = $wsh.CreateShortcut($tmpLnk)
$sc.TargetPath = $exePath
$sc.WorkingDirectory = (Split-Path -Parent $exePath)
$sc.WindowStyle = 1
$sc.IconLocation = "$exePath,0"
$sc.Description = 'Soundcore PC v2.0 - Giao dien dieu khien tai nghe Anker Soundcore'
$sc.Save()

$desktopDir = [Environment]::GetFolderPath('Desktop')
$programsDir = [Environment]::GetFolderPath('Programs')

foreach ($dir in @($desktopDir, $programsDir)) {
    if ($dir -and (Test-Path -LiteralPath $dir)) {
        $dest = Join-Path $dir 'Soundcore PC.lnk'
        Copy-Item -LiteralPath $tmpLnk -Destination $dest -Force
        Write-Output "Updated shortcut: $dest"
    }
}

Remove-Item -LiteralPath $tmpLnk -Force -ErrorAction SilentlyContinue
