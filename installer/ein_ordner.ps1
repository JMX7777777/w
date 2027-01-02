# Alles von Watson in EINEN Ordner: %USERPROFILE%\Watson mit Programm, Daten und Gehirn (Wunsch des Nutzers, 02.01.2027).
# Ganz oder gar nicht: Klappt ein Schritt nicht, kommt alles an den alten Platz zurück. An den alten Plätzen bleiben nur Wegweiser
# (Verzeichnis-Verknüpfungen), damit auch alte Einträge weiter funktionieren. Watson muss vorher beendet sein.
param([string]$Haus = (Join-Path $env:USERPROFILE "Watson"), [string]$Lokal = $env:LOCALAPPDATA, [switch]$NurOrdner)
$ErrorActionPreference = "Stop"
$paare = @(@((Join-Path $Lokal "Programs\Watson"), (Join-Path $Haus "Programm")),
           @((Join-Path $Lokal "Watson"), (Join-Path $Haus "Daten")),
           @((Join-Path $Lokal "Watson-Gehirn"), (Join-Path $Haus "Gehirn")))
function IstWegweiser($p) { [bool]((Get-Item -LiteralPath $p -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) }

$offen = @($paare | Where-Object { (Test-Path -LiteralPath $_[0]) -and -not (IstWegweiser $_[0]) })
foreach ($p in $offen) {
    if (Test-Path -LiteralPath $p[1]) { Write-Output "Abbruch: $($p[1]) gibt es schon."; exit 1 }
    if ([IO.Path]::GetPathRoot($p[0]) -ne [IO.Path]::GetPathRoot($p[1])) { Write-Output "Abbruch: anderes Laufwerk."; exit 1 }
}
New-Item -ItemType Directory -Force $Haus | Out-Null
$fertig = @()
try {
    foreach ($p in $offen) {
        [IO.Directory]::Move($p[0], $p[1])              # gleiches Laufwerk: nur umbenennen, nichts wird kopiert
        $fertig += , $p
        New-Item -ItemType Junction -Path $p[0] -Target $p[1] | Out-Null
    }
} catch {
    $grund = $_.Exception.Message
    [array]::Reverse($fertig)
    foreach ($p in $fertig) {
        if (Test-Path -LiteralPath $p[0]) { [IO.Directory]::Delete($p[0]) }       # nur der Wegweiser, nie der Inhalt
        [IO.Directory]::Move($p[1], $p[0])
    }
    Write-Output "Abbruch, alles ist wieder am alten Platz: $grund"; exit 1
}
function Neu([string]$t) {
    foreach ($p in $paare) {
        $muster = [regex]::Escape($p[0]) + '(?=\\|"|$)'
        $t = [regex]::Replace($t, $muster, $p[1].Replace('$', '$$'), "IgnoreCase")
    }
    $t
}
$mcp = Join-Path $Haus "Daten\mcp.json"
if (Test-Path $mcp) {
    $t = [IO.File]::ReadAllText($mcp)
    foreach ($p in $paare) { $t = [regex]::Replace($t, [regex]::Escape($p[0].Replace('\', '\\')) + '(?=\\|"|$)', $p[1].Replace('\', '\\').Replace('$', '$$'), "IgnoreCase") }
    [IO.File]::WriteAllText($mcp, $t, (New-Object Text.UTF8Encoding($false)))
}
if (-not $NurOrdner) {
    $run = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
    $r = Get-ItemProperty $run
    foreach ($n in @($r.PSObject.Properties | Where-Object { $_.Name -notlike "PS*" -and $_.Value -is [string] } | ForEach-Object Name)) {
        $neu = Neu $r.$n
        if ($neu -ne $r.$n) { Set-ItemProperty $run -Name $n -Value $neu }
    }
    foreach ($n in "W", "Watson") {
        $u = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$n"
        if (Test-Path $u) {
            $e = Get-ItemProperty $u
            foreach ($f in "DisplayIcon", "InstallLocation", "UninstallString", "QuietUninstallString") { if ($e.$f) { Set-ItemProperty $u -Name $f -Value (Neu $e.$f) } }
        }
    }
    $sh = New-Object -ComObject WScript.Shell
    foreach ($o in [Environment]::GetFolderPath("Programs"), [Environment]::GetFolderPath("Desktop"), (Join-Path $env:APPDATA "Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar")) {
        Get-ChildItem $o -Filter *.lnk -ErrorAction SilentlyContinue | ForEach-Object {
            $l = $sh.CreateShortcut($_.FullName)
            if ((Neu "$($l.TargetPath)|$($l.Arguments)") -ne "$($l.TargetPath)|$($l.Arguments)") {
                $l.TargetPath = Neu $l.TargetPath; $l.Arguments = Neu $l.Arguments; $l.WorkingDirectory = Neu $l.WorkingDirectory
                $l.IconLocation = Neu $l.IconLocation; $l.Save()
            }
        }
    }
}
Write-Output "Fertig: $Haus"
exit 0
