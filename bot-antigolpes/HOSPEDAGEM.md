# Execução em VPS Linux

`bot-antigolpes.service` é um modelo para instalação em servidor autorizado. Nenhum servidor foi acessado, assinatura contratada ou publicação realizada.

Requisitos: Python 3.10+, systemd, HTTPS de saída para Telegram, CPU e memória para os modelos. O long polling não exige abrir porta pública. A mídia foi conferida no Windows; Linux exige sua própria validação, incluindo bibliotecas de sistema do OpenCV conforme a distribuição.

1. Criar o usuário de serviço `bot-antigolpes`, sem login interativo, e instalar o código em `/opt/bot-antigolpes`.
2. Criar `/opt/bot-antigolpes/venv`, instalar `requirements-media.txt` e bibliotecas de sistema necessárias.
3. Criar `/var/lib/bot-antigolpes/models`, propriedade do usuário de serviço. Executar `preparar_midias.py --destino /var/lib/bot-antigolpes/models/whisper-base` com o ambiente virtual. O preparo baixa modelos públicos.
4. Criar `/etc/bot-antigolpes.env`, propriedade de root e permissão `0600`, contendo `TELEGRAM_BOT_TOKEN=seu_token`. Inserir diretamente no servidor, fora do histórico e de arquivos publicados.
5. Revisar e copiar o serviço para `/etc/systemd/system/`; executar `systemctl daemon-reload`.
6. Parar a instância local antes de iniciar a do servidor, evitando conflito com o mesmo token.
7. Executar `systemctl enable --now bot-antigolpes`, conferir `systemctl status bot-antigolpes` e testar texto, imagem e áudio no Telegram.

O serviço reinicia em falhas e limita a duas partidas em cinco minutos. Depois de corrigir falhas repetidas, usar `systemctl reset-failed bot-antigolpes`. Revise caminhos, dependências e permissões para sua distribuição.

Para publicar nesta conversa ainda são necessários identificação da VPS, acesso autorizado e destino confirmado. Não envie senhas no chat. Não houve dimensionamento nem garantia de disponibilidade 24 horas.
