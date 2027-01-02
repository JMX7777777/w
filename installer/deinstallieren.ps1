# W (früher Watson) deinstallieren (wird aus „Apps & Features“ aufgerufen) – Englisch oder Deutsch, je nach Watsons Menüsprache
param([switch]$Still, [switch]$DatenLoeschen)
Add-Type -AssemblyName System.Windows.Forms
$Ziel = Split-Path -Parent $MyInvocation.MyCommand.Path
$Daten = if ((Split-Path $Ziel -Leaf) -eq "Programm") { Join-Path (Split-Path $Ziel -Parent) "Daten" } else { Join-Path $env:LOCALAPPDATA "Watson" }
$de = $false
try { $de = ((Get-Content (Join-Path $Daten "einstellungen.json") -Raw -Encoding UTF8 | ConvertFrom-Json).ui_sprache -eq "de") } catch {}
$T = if ($de) { @{
    frage = "W wirklich deinstallieren?"
    daten = "Sollen auch deine persönlichen Daten gelöscht werden (Einstellungen und Gespräche)?`n`n'Nein' (empfohlen) behält sie – bei einer neuen Installation ist dann alles wieder da.`nDein Gedächtnis-Ordner (Benutzer\Watson) und deine Schlüssel im Windows-Tresor bleiben in jedem Fall erhalten."
    fertig = "W wurde deinstalliert." } } else { @{
    frage = "Really uninstall W?"
    daten = "Should your personal data be deleted too (settings and conversations)?`n`n'No' (recommended) keeps them – after a new installation everything is back.`nYour memory folder (User\Watson) and your keys in the Windows vault are kept in any case."
    fertig = "W has been uninstalled." } }

if (-not $Still) {
    $a = [System.Windows.Forms.MessageBox]::Show($T.frage, "W", "YesNo", "Question")
    if ($a -ne "Yes") { exit }
    $d = [System.Windows.Forms.MessageBox]::Show($T.daten, "W", "YesNo", "Question")
    $DatenLoeschen = ($d -eq "Yes")
}
Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object { $_.CommandLine -like "*$Ziel*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
Start-Sleep -Milliseconds 800
# Verknüpfungen heißen wie die Assistentin (z. B. „Wendy“) – darum alle .lnk prüfen, die auf DIESE Installation zeigen
foreach ($o in @([Environment]::GetFolderPath("Programs"), [Environment]::GetFolderPath("Desktop"))) {
    Get-ChildItem $o -Filter *.lnk -ErrorAction SilentlyContinue | ForEach-Object {
        $t = (New-Object -ComObject WScript.Shell).CreateShortcut($_.FullName).Arguments
        if ($t -like "*$Ziel*") { Remove-Item $_.FullName -Force }      # nur UNSERE Verknüpfungen
    }
}
# Autostart nur entfernen, wenn er auf DIESE Installation zeigt
$run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
foreach ($n in "W", "W-Helfer", "Watson") {
    $wert = (Get-ItemProperty $run -Name $n -ErrorAction SilentlyContinue).$n
    if ($wert -and $wert -like "*$Ziel*") { Remove-ItemProperty $run -Name $n -ErrorAction SilentlyContinue }
}
foreach ($n in "W", "Watson") { Remove-Item "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$n" -Recurse -Force -ErrorAction SilentlyContinue }
if ($DatenLoeschen -and (Test-Path $Daten)) { Remove-Item $Daten -Recurse -Force -ErrorAction SilentlyContinue }
# Wegweiser von früher (installer/ein_ordner.ps1): nur die Verknüpfung, nie der Inhalt. Der zu den Daten geht nur mit den Daten.
$weg = @("Programs\Watson"); if ($DatenLoeschen) { $weg += "Watson" }
foreach ($w in $weg) {
    $p = Join-Path $env:LOCALAPPDATA $w
    if ((Test-Path $p) -and ((Get-Item $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { [IO.Directory]::Delete($p) }
}
# Programm-Ordner löschen (die laufende Datei zuletzt über einen kurzen Hintergrund-Befehl)
Get-ChildItem $Ziel -Force | Where-Object { $_.Name -ne "deinstallieren.ps1" } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Start-Process cmd.exe -ArgumentList "/c timeout /t 2 >nul & rmdir /s /q `"$Ziel`"" -WindowStyle Hidden
if (-not $Still) { [System.Windows.Forms.MessageBox]::Show($T.fertig, "W") | Out-Null }
