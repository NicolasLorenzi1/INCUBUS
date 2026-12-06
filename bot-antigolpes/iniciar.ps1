$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath $PSScriptRoot
$tokenCriado = $false
try {
    if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
        throw 'Instale Python 3.10 ou superior e habilite a opção de adicioná-lo ao PATH.'
    }
    if (-not $env:TELEGRAM_BOT_TOKEN) {
        $tokenProtegido = Read-Host 'Token do BotFather (entrada oculta)' -AsSecureString
        $credencial = New-Object System.Net.NetworkCredential('', $tokenProtegido)
        $env:TELEGRAM_BOT_TOKEN = $credencial.Password
        $credencial = $null
        $tokenProtegido.Dispose()
        $tokenCriado = $true
    }
    & python bot.py
    $codigoSaida = $LASTEXITCODE
}
finally {
    if ($tokenCriado) {
        Remove-Item Env:TELEGRAM_BOT_TOKEN -ErrorAction SilentlyContinue
    }
    Pop-Location
}
exit $codigoSaida
