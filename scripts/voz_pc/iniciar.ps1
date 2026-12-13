<#
Arranca la voz de la app en este PC: VoiceStudio (OmniVoice) en Docker con la GPU y el túnel de ngrok.

Lo corre la tarea programada "CiudadanIA - voz" al iniciar sesión (ver instalar.ps1); también se puede correr a mano.
Es idempotente: si algo ya está arriba, lo deja como está.

1. Abre Docker Desktop si el motor no responde y espera a que esté listo.
2. Descarga la imagen si falta y crea el contenedor "voicestudio" (GPU, solo en 127.0.0.1:3900, reinicio automático,
   modelos en el volumen omnivoice-data para no bajarlos otra vez).
3. Abre ngrok hacia 127.0.0.1:3900 con el dominio fijo de la cuenta y escribe la URL pública en el registro.
4. Calienta el modelo con una frase corta (la primera vez baja ~2,4 GB de pesos).

La clave (VOICESTUDIO_API_KEY) se lee del archivo .env indicado en config.json; nunca se escribe en el registro.
Registro: %LOCALAPPDATA%\CiudadanIA\voz\voz.log
#>
$ErrorActionPreference = "Continue"  # los errores de docker/ngrok se revisan con $LASTEXITCODE
$Base = Join-Path $env:LOCALAPPDATA "CiudadanIA\voz"
New-Item -ItemType Directory -Force -Path $Base | Out-Null
$Log = Join-Path $Base "voz.log"
function Write-Voz([string]$msg) { "$(Get-Date -Format s)  $msg" | Add-Content -Path $Log -Encoding utf8 }

$cfgFile = Join-Path $PSScriptRoot "config.json"
if (-not (Test-Path $cfgFile)) { $cfgFile = Join-Path $Base "config.json" }
$Cfg = Get-Content $cfgFile -Raw | ConvertFrom-Json
$Imagen = $Cfg.imagen
$Puerto = [int]$Cfg.puerto
$Nombre = "voicestudio"
# Sube este número al cambiar cómo se crea el contenedor o el túnel: el script los recrea solos.
$Version = "2"

$Clave = (Get-Content $Cfg.env_file | Where-Object { $_ -match '^VOICESTUDIO_API_KEY=' } | Select-Object -First 1) -replace '^VOICESTUDIO_API_KEY=', ''
if (-not $Clave) { Write-Voz "ERROR: falta VOICESTUDIO_API_KEY en $($Cfg.env_file)"; exit 1 }

Write-Voz "Inicio"

# 1. Docker
function Test-Docker { docker info --format '{{.ServerVersion}}' 2>$null | Out-Null; return $LASTEXITCODE -eq 0 }
if (-not (Test-Docker)) {
    $dd = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (Test-Path $dd) { Write-Voz "Abriendo Docker Desktop"; Start-Process $dd }
    $limite = (Get-Date).AddMinutes(5)
    while (-not (Test-Docker)) {
        if ((Get-Date) -gt $limite) { Write-Voz "ERROR: Docker no respondió en 5 minutos"; exit 1 }
        Start-Sleep -Seconds 5
    }
}
Write-Voz "Docker listo"

# 2. Imagen y contenedor
docker image inspect $Imagen 2>$null | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Voz "Descargando $Imagen (varios GB, solo la primera vez)"
    docker pull --quiet $Imagen 2>&1 | ForEach-Object { Write-Voz "  $_" }
    if ($LASTEXITCODE -ne 0) { Write-Voz "ERROR: no se pudo descargar la imagen"; exit 1 }
}
$estado = docker inspect -f '{{.State.Status}}' $Nombre 2>$null
$existe = $LASTEXITCODE -eq 0
# Las etiquetas se leen en JSON: PowerShell 5.1 quita las comillas internas de los argumentos de docker.
$etiqueta = if ($existe) { (docker inspect -f '{{json .Config.Labels}}' $Nombre 2>$null | ConvertFrom-Json).'ciudadania.voz' }
if ($existe -and $etiqueta -ne $Version) {
    Write-Voz "Recreando el contenedor con la configuración $Version (los modelos y la licencia siguen en el volumen)"
    docker rm -f $Nombre | Out-Null
    $existe = $false
}
if (-not $existe) {
    Write-Voz "Creando el contenedor $Nombre"
    $env:OMNIVOICE_API_KEY = $Clave  # se pasa por nombre: la clave no queda en la línea de comandos
    # IDLE_TIMEOUT 24 h: el modelo queda en la GPU (~2,5 GB) y no tarda en recargar después de un rato sin uso.
    docker run -d --name $Nombre --gpus all --restart unless-stopped --label "ciudadania.voz=$Version" `
        -p "127.0.0.1:${Puerto}:3900" `
        -e OMNIVOICE_API_KEY `
        -e OMNIVOICE_DATA_DIR=/app/omnivoice_data `
        -e OMNIVOICE_ANALYTICS_DISABLED=1 `
        -e OMNIVOICE_IDLE_TIMEOUT_S=86400 `
        -v omnivoice-data:/app/omnivoice_data `
        $Imagen | Out-Null
    Remove-Item Env:OMNIVOICE_API_KEY
    if ($LASTEXITCODE -ne 0) { Write-Voz "ERROR: no se pudo crear el contenedor"; exit 1 }
} elseif ($estado -ne "running") {
    Write-Voz "Encendiendo el contenedor ($estado)"
    docker start $Nombre | Out-Null
}
$limite = (Get-Date).AddMinutes(5)
while ($true) {
    try { Invoke-RestMethod -Uri "http://127.0.0.1:$Puerto/system/info" -Headers @{ Authorization = "Bearer $Clave" } -TimeoutSec 5 | Out-Null; break } catch {}
    if ((Get-Date) -gt $limite) { Write-Voz "ERROR: VoiceStudio no respondió en 5 minutos (docker logs $Nombre)"; exit 1 }
    Start-Sleep -Seconds 5
}
Write-Voz "VoiceStudio responde en 127.0.0.1:$Puerto"

# 3. Túnel. La política de ngrok solo deja pasar lo que usa la API (generar audio y la consulta de estado):
#    la interfaz, el historial, los modelos y la administración de VoiceStudio no se ven desde internet.
$Politica = Join-Path $Base "politica-ngrok.yml"
@"
on_http_request:
  - expressions:
      - "!((req.method == 'POST' && req.url.path == '/v1/audio/speech') || (req.method == 'GET' && req.url.path == '/system/info'))"
    actions:
      - type: deny
        config:
          status_code: 404
"@ | Set-Content -Path $Politica -Encoding ascii
$Marca = Join-Path $Base "ngrok.version"
$NgrokLog = Join-Path $Base "ngrok.log"
function Get-Url {
    try { (Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 3).tunnels |
          Where-Object { $_.config.addr -match ":$Puerto$" } | Select-Object -First 1 -ExpandProperty public_url } catch { $null }
}
$url = Get-Url
if ($url -and (-not (Test-Path $Marca) -or (Get-Content $Marca -Raw).Trim() -ne $Version)) {
    Write-Voz "Reiniciando ngrok con la política $Version"
    Get-CimInstance Win32_Process -Filter "Name='ngrok.exe'" | Where-Object { $_.CommandLine -like "*$NgrokLog*" } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Start-Sleep -Seconds 2
    $url = $null
}
if (-not $url) {
    $args_ngrok = @("http", "127.0.0.1:$Puerto", "--log", "`"$NgrokLog`"", "--traffic-policy-file", "`"$Politica`"")
    if ($Cfg.dominio) { $args_ngrok += "--url=$($Cfg.dominio)" }
    Start-Process -FilePath "ngrok" -ArgumentList $args_ngrok -WindowStyle Hidden
    $limite = (Get-Date).AddMinutes(1)
    while (-not ($url = Get-Url)) {
        if ((Get-Date) -gt $limite) { Write-Voz "ERROR: ngrok no abrió el túnel (ver ngrok.log)"; exit 1 }
        Start-Sleep -Seconds 2
    }
}
Set-Content -Path $Marca -Value $Version -Encoding ascii
Write-Voz "Túnel: $url"
Set-Content -Path (Join-Path $Base "url.txt") -Value $url -Encoding utf8

# 4. Calentar el modelo (la primera vez descarga los pesos; puede tardar varios minutos)
# Con una frase de largo real: con "Hola." el primer audio de verdad aún tardaba ~60 s.
$frases = @(
    "Hola. Para reclamar el depósito del arriendo, primero intente conciliar. Lleve el contrato y los recibos de pago.",
    "Puede acudir gratis a un consultorio jurídico universitario o a la Defensoría del Pueblo."
)
foreach ($frase in $frases) {
    try {
        $cuerpo = @{ model = "omnivoice"; input = $frase; language = "es"; response_format = "mp3" } | ConvertTo-Json
        $t = [Diagnostics.Stopwatch]::StartNew()
        Invoke-WebRequest -Uri "http://127.0.0.1:$Puerto/v1/audio/speech" -Method Post -ContentType "application/json; charset=utf-8" `
            -Headers @{ Authorization = "Bearer $Clave" } -Body ([Text.Encoding]::UTF8.GetBytes($cuerpo)) -TimeoutSec 900 `
            -UseBasicParsing -OutFile (Join-Path $Base "calentar.mp3")
        Write-Voz ("Modelo listo ({0:N1} s)" -f $t.Elapsed.TotalSeconds)
    } catch { Write-Voz "Aviso: el calentamiento falló: $($_.Exception.Message)" }
}
Write-Voz "Listo"
