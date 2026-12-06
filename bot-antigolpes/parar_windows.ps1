param([Parameter(Mandatory=$true)][string]$Config)
$ErrorActionPreference = 'Stop'
$configuracao = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
$tarefaBot = Get-ScheduledTask -TaskName 'BotAntigolpesTelegramV2' -ErrorAction SilentlyContinue
if ($tarefaBot -and $tarefaBot.Description -eq 'Bot antigolpes local deste projeto') {
    Stop-ScheduledTask -TaskName 'BotAntigolpesTelegramV2'
}
if (Test-Path -LiteralPath $configuracao.HealthFile) {
    $saudeBot = Get-Content -LiteralPath $configuracao.HealthFile -Raw | ConvertFrom-Json
    $processoBot = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + [int]$saudeBot.pid)
    if ($processoBot -and $processoBot.ExecutablePath -eq $configuracao.PythonExecutable -and $processoBot.CommandLine -match '\bbot\.py\b') {
        Stop-Process -Id $processoBot.ProcessId
    }
}
Write-Output 'Solicitada a parada desta instancia. O inicio no proximo login continua habilitado.'
