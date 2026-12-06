param([Parameter(Mandatory=$true)][string]$Config)
$ErrorActionPreference = 'Stop'
$configuracao = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$mutexBot = New-Object System.Threading.Mutex($false, 'Local\BotAntigolpesTelegramV2')
if (-not $mutexBot.WaitOne(0)) { $mutexBot.Dispose(); exit 0 }
$codigoSaida = 0
try {
    $segredoBot = Import-Clixml -LiteralPath $configuracao.TokenFile
    $credencialBot = New-Object System.Net.NetworkCredential('', $segredoBot)
    $env:TELEGRAM_BOT_TOKEN = $credencialBot.Password
    $credencialBot = $null
    $segredoBot.Dispose()
    $env:BOT_MODEL_DIR = $configuracao.ModelDir
    $env:BOT_OFFSET_FILE = $configuracao.OffsetFile
    $env:BOT_HEALTH_FILE = $configuracao.HealthFile
    $env:HF_HUB_DISABLE_TELEMETRY = '1'
    $env:HF_HUB_OFFLINE = '1'
    $env:PYTHONUTF8 = '1'
    $falhasRapidas = 0
    Push-Location -LiteralPath $configuracao.BotDir
    try {
        while ($falhasRapidas -lt 2) {
            $inicioBot = Get-Date
            & $configuracao.PythonExecutable 'bot.py' *> $null
            $codigoSaida = $LASTEXITCODE
            if ($codigoSaida -eq 0) { break }
            if (((Get-Date) - $inicioBot).TotalSeconds -ge 60) { $falhasRapidas = 0 }
            $falhasRapidas++
            if ($falhasRapidas -lt 2) { Start-Sleep -Seconds 10 }
        }
    }
    finally { Pop-Location }
    if ($falhasRapidas -ge 2) {
        'O bot parou após duas falhas rápidas consecutivas. Execute iniciar.ps1 para diagnosticar sem divulgar o token.' |
            Set-Content -LiteralPath $configuracao.StatusFile -Encoding UTF8
    }
}
catch {
    'Falha na inicialização local. Confira a configuração e a credencial protegida.' |
        Set-Content -LiteralPath $configuracao.StatusFile -Encoding UTF8
    $codigoSaida = 1
}
finally {
    Remove-Item Env:TELEGRAM_BOT_TOKEN -ErrorAction SilentlyContinue
    $mutexBot.ReleaseMutex()
    $mutexBot.Dispose()
}
exit $codigoSaida
