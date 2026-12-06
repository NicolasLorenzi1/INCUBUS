param([Parameter(Mandatory=$true)][string]$Config)
$ErrorActionPreference = 'Stop'
try {
    $configuracao = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    Write-Host 'Configuracao local do bot. O token sera protegido para seu usuario do Windows.'
    $tokenProtegido = Read-Host 'Cole o token do BotFather (entrada oculta)' -AsSecureString
    $credencialBot = New-Object System.Net.NetworkCredential('', $tokenProtegido)
    $env:TELEGRAM_BOT_TOKEN = $credencialBot.Password
    $credencialBot = $null
    # Validar sem escrever o token em argumentos, arquivos ou mensagens de erro.
    Push-Location -LiteralPath $configuracao.BotDir
    try {
        $saidaVerificacao = & $configuracao.PythonExecutable 'validar_config.py' 2>&1
        if ($LASTEXITCODE -ne 0) { throw 'Nao foi possivel validar o token ou existe um webhook ativo. Nada foi alterado.' }
    }
    finally { Pop-Location }
    $tokenProtegido | Export-Clixml -LiteralPath $configuracao.TokenFile
    $tokenProtegido.Dispose()
    $identidadeBot = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $aclToken = New-Object System.Security.AccessControl.FileSecurity
    $aclToken.SetAccessRuleProtection($true, $false)
    $regraToken = New-Object System.Security.AccessControl.FileSystemAccessRule($identidadeBot, 'FullControl', 'Allow')
    $aclToken.AddAccessRule($regraToken)
    Set-Acl -LiteralPath $configuracao.TokenFile -AclObject $aclToken
    $argumentosBot = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -WindowStyle Hidden -File "' +
        (Join-Path $configuracao.BotDir 'supervisor.ps1') + '" -Config "' + (Resolve-Path -LiteralPath $Config).Path + '"'
    $acaoBot = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argumentosBot -WorkingDirectory $configuracao.BotDir
    $gatilhoBot = New-ScheduledTaskTrigger -AtLogOn -User $identidadeBot
    $principalBot = New-ScheduledTaskPrincipal -UserId $identidadeBot -LogonType Interactive -RunLevel Limited
    $opcoesBot = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew
    $tarefaAnterior = Get-ScheduledTask -TaskName 'BotAntigolpesTelegramV2' -ErrorAction SilentlyContinue
    if ($tarefaAnterior -and $tarefaAnterior.Description -ne 'Bot antigolpes local deste projeto') {
        throw 'Ja existe outra tarefa com este nome. A tarefa existente nao foi alterada.'
    }
    Register-ScheduledTask -TaskName 'BotAntigolpesTelegramV2' -Action $acaoBot -Trigger $gatilhoBot -Principal $principalBot -Settings $opcoesBot -Description 'Bot antigolpes local deste projeto' -Force | Out-Null
    # Trocar somente a instancia antiga identificada neste projeto, apos validar e salvar a credencial.
    if ($configuracao.LegacyProcessId) {
        $instanciaAnterior = Get-CimInstance Win32_Process -Filter ('ProcessId = ' + [int]$configuracao.LegacyProcessId)
        if ($instanciaAnterior -and $instanciaAnterior.ParentProcessId -eq [int]$configuracao.LegacyParentId -and
            $instanciaAnterior.Name -match '^python(w)?\.exe$' -and $instanciaAnterior.CommandLine -match '\bbot\.py\b') {
            Stop-Process -Id $instanciaAnterior.ProcessId
        }
    }
    Start-ScheduledTask -TaskName 'BotAntigolpesTelegramV2'
    Write-Host 'Configuracao salva. Inicio automatico no login e execucao em segundo plano ativados.'
    Write-Host 'O computador precisa permanecer ligado, conectado e sem suspensao.'
}
catch { Write-Host 'Configuracao interrompida. O token nao sera exibido. Confira token, conexao e permissoes da tarefa.' }
finally { Remove-Item Env:TELEGRAM_BOT_TOKEN -ErrorAction SilentlyContinue }
Read-Host 'Pressione Enter para fechar'
