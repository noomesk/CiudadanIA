<#
Instala el arranque automático de la voz en este PC (sin permisos de administrador).

- Copia iniciar.ps1 a %LOCALAPPDATA%\CiudadanIA\voz y escribe ahí config.json (rutas y puerto; sin secretos).
- Registra la tarea programada "CiudadanIA - voz": corre iniciar.ps1 cada vez que este usuario inicia sesión
  (Docker Desktop vive en la sesión del usuario) y la lanza una vez ahora.

    powershell -ExecutionPolicy Bypass -File scripts\voz_pc\instalar.ps1 -EnvFile C:\ruta\a\.env [-Dominio mi-dominio.ngrok-free.app]
    Desinstalar: Unregister-ScheduledTask -TaskName "CiudadanIA - voz" -Confirm:$false
#>
param(
    [Parameter(Mandatory = $true)][string]$EnvFile,
    [string]$Dominio = "",
    [int]$Puerto = 3900,
    [string]$Imagen = "ghcr.io/debpalash/voicestudio:stable"
)
$ErrorActionPreference = "Stop"
$Usuario = [Security.Principal.WindowsIdentity]::GetCurrent().Name  # p. ej. PC\usuario
$Base = Join-Path $env:LOCALAPPDATA "CiudadanIA\voz"
New-Item -ItemType Directory -Force -Path $Base | Out-Null
Copy-Item (Join-Path $PSScriptRoot "iniciar.ps1") (Join-Path $Base "iniciar.ps1") -Force
@{ env_file = (Resolve-Path $EnvFile).Path; dominio = $Dominio; puerto = $Puerto; imagen = $Imagen } |
    ConvertTo-Json | Set-Content -Path (Join-Path $Base "config.json") -Encoding utf8

$accion = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$(Join-Path $Base 'iniciar.ps1')`""
$disparo = New-ScheduledTaskTrigger -AtLogOn -User $Usuario
$ajustes = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Hours 2) -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 5)
$quien = New-ScheduledTaskPrincipal -UserId $Usuario -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "CiudadanIA - voz" -Action $accion -Trigger $disparo -Settings $ajustes -Principal $quien `
    -Description "Voz de la app: VoiceStudio en Docker (GPU) y túnel ngrok. Ver scripts/voz_pc en el repo." -Force | Out-Null
Start-ScheduledTask -TaskName "CiudadanIA - voz"
"Instalado. Registro: $(Join-Path $Base 'voz.log')"
