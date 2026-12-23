# Crea el acceso directo de ALPHA. Lo ejecuta CREAR_ACCESO_DIRECTO.cmd.
# No instala nada, no toca el registro y no configura ningun inicio automatico.
param(
    [Parameter(Mandatory = $true)][string]$Interprete,
    [Parameter(Mandatory = $true)][string]$Carpeta,
    [switch]$Escritorio
)
$ErrorActionPreference = 'Stop'

try {
$raiz = [IO.Path]::GetFullPath($Carpeta)
$programa = [IO.Path]::Combine($raiz, 'alpha.py')
$icono = [IO.Path]::Combine($raiz, 'ui', 'icono.ico')
if (-not (Test-Path -LiteralPath $Interprete)) { throw "No se encontro el interprete $Interprete" }
if (-not (Test-Path -LiteralPath $programa)) { throw "No se encontro alpha.py en $raiz" }

$destinos = @([IO.Path]::Combine([Environment]::GetFolderPath('Programs'), 'ALPHA.lnk'))
if ($Escritorio) {
    $destinos += [IO.Path]::Combine([Environment]::GetFolderPath('Desktop'), 'ALPHA.lnk')
}

$shell = New-Object -ComObject WScript.Shell
foreach ($destino in $destinos) {
    $enlace = $shell.CreateShortcut($destino)
    $enlace.TargetPath = $Interprete
    $enlace.Arguments = '-E -s -B "' + $programa + '"'
    $enlace.WorkingDirectory = $raiz
    $enlace.Description = 'ALPHA, asistente local de GELA Engineering Lab'
    $enlace.WindowStyle = 1
    if (Test-Path -LiteralPath $icono) { $enlace.IconLocation = $icono }
    $enlace.Save()
    Write-Output "Acceso directo creado: $destino"
}
}
catch {
    # Con -File, un error sin capturar ya devuelve 1, pero el .cmd no debe
    # depender de ese detalle para enterarse de que no se creo nada.
    Write-Output $_.Exception.Message
    exit 1
}
