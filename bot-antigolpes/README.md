# Bot antigolpes para Telegram — versão 2

Análise de texto, leitura de imagens e transcrição de áudio no computador do operador. Usa os 40 critérios e 320 pesos dos PDFs fornecidos. Responde de forma curta, com nível de risco, tipo de golpe e uma orientação (a pontuação e os motivos não são exibidos ao usuário).

## Ativação neste computador

O ambiente Python e os modelos já estão em `work/telegram-runtime`, fora do pacote distribuível. A configuração local sem segredos está em `work/telegram-runtime/config.json`. Execute a partir desta pasta:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\configurar_windows.ps1 -Config ..\..\work\telegram-runtime\config.json
```

Insira o token do [BotFather](https://t.me/BotFather) na entrada oculta. A configuração valida o token e verifica se existe webhook antes de trocar a instância antiga. Salva o token cifrado com DPAPI, utilizável pelo mesmo usuário do Windows, em `work/telegram-runtime/token-protegido.xml`, com acesso ao arquivo restrito a esse usuário. Nunca distribua o token, esse arquivo ou a pasta de runtime.

A tarefa `BotAntigolpesTelegramV2` inicia no login e executa o supervisor em segundo plano. Não exige janela aberta. O computador ainda precisa estar ligado, conectado e sem suspensão. Após duas falhas rápidas consecutivas, o supervisor para e escreve uma mensagem genérica em `status.txt`. A tarefa não inicia antes do login.

Para parar: `powershell -File .\parar_windows.ps1 -Config ..\..\work\telegram-runtime\config.json`. Para voltar: `Start-ScheduledTask -TaskName BotAntigolpesTelegramV2`. Não execute duas instâncias com o mesmo token. `health.json` contém somente PID, versão e instante da última leitura da API; não comprova entrega de uma mensagem específica.

## Instalação em outro computador

Python 3.10 ou superior. Texto usa a biblioteca padrão; mídia requer as dependências e modelos:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-media.txt
.\.venv\Scripts\python.exe preparar_midias.py --destino .\modelos\whisper-base
```

O preparo baixa somente modelos públicos. Não exige conta ChatGPT e não envia mensagens a serviços de IA. O modelo de áudio não é baixado automaticamente durante o atendimento.

Crie uma pasta de runtime e um JSON fora da pasta distribuível, com caminhos absolutos para `BotDir`, `PythonExecutable`, `ModelDir`, `TokenFile`, `OffsetFile`, `HealthFile` e `StatusFile`. Execute `configurar_windows.ps1 -Config caminho-do-config.json`. Políticas do computador podem impedir o Agendador de Tarefas. O ZIP não inclui token, ambiente virtual ou modelos grandes. `requirements-lock-windows.txt` registra as versões conferidas neste computador; `requirements-media.txt` fixa as dependências diretas e a versão compatível de PyAV.

## Uso

| Comando | Função |
| --- | --- |
| `/start`, `/ajuda` | Instruções |
| `/sobre`, `/como_funciona` | Objetivo e critérios |
| `/privacidade` | Uso dos dados |
| `/contexto` | Duas perguntas para resultado ambíguo |
| `/confirmar` | Analisar o texto extraído |
| `/editar` | Digitar texto corrigido antes de confirmar |
| `/cancelar` | Descartar conteúdo pendente |

Use conversa privada. Envie texto, foto, PNG/JPEG/WebP, mensagem de voz ou áudio. Limites: **10 MB**, **2 minutos por áudio**, **16 milhões de pixels por imagem**. Arquivos não compatíveis exigem transcrição manual. O processamento de mídia é sequencial, adequado a pequeno volume.

Legendas entram no texto a confirmar. O bot sempre pede confirmação antes de analisar mídia e permite correção. A prévia pode ser parcial, com aviso; a análise considera o texto completo. Acima de 12.000 caracteres, pede trecho menor, sem análise parcial silenciosa.

O texto pendente expira logicamente em 10 minutos e é removido na limpeza entre leituras de mensagens. Há no máximo 128 sessões. Reiniciar descarta todas. Contexto não confirma identidade: número desconhecido soma o peso existente na tabela; cobrança antecipada acrescenta orientação, sem inventar peso.

## Critérios e limites

Cada característica de `rules.json` pontua uma vez por tipo. A maior soma define o resultado:

| Maior soma | Resultado |
| --- | --- |
| 0 | Inconclusivo |
| 1–3 | Baixo |
| 4–7 | Moderado |
| 8+ | Alto |

As faixas são uma decisão de implementação, não constam no PDF e não foram validadas estatisticamente. Ajuste `thresholds` apenas com inteiros positivos e `high > moderate`. Pontuação não é porcentagem de fraude.

O contexto reconhece orientações explícitas por oração, como “nunca informe sua senha”, preservando pedidos positivos posteriores. Não interpreta toda negação, ironia ou contexto. Mensagens legítimas sobre bancos, processos e sorteios ainda podem pontuar. Alerta não acusa o remetente; risco baixo não comprova segurança.

PIX, transferência, urgência, pedido de dinheiro, pressão para pagar e número desconhecido isolados não determinam o tipo. Empates são apresentados na linha “Tipo de golpe”. A pontuação continua sendo calculada internamente, mas não aparece na resposta; para mostrar só o nível e o tipo, defina `SHOW_GUIDANCE = False` em `analyzer.py`.

## Avaliação e testes

```powershell
python -m unittest discover -s tests -v
python evaluate.py
python bot.py --analisar "Troquei de número, sou seu filho. Preciso de dinheiro urgente, faça um PIX."
```

[AVALIACAO.md](AVALIACAO.md) mostra métricas e falhas conhecidas: 48 mensagens fictícias, divididas em 16 de regressão e 32 de avaliação. Não são dados de vítimas nem validação em produção. Um conjunto independente maior continua necessário.

Testes da API usam simulação. A prova de OCR usou imagem artificial com PIX e prêmio. A prova de áudio usou voz sintética em inglês; confirma o funcionamento, sem medir precisão em português. O idioma é detectado automaticamente. Confira sempre o texto extraído.

## Privacidade e operação

- Mensagens e respostas passam pelo Telegram. Não há uso de ChatGPT, inferência remota, analytics ou importação de conteúdo de conta.
- Arquivos recebidos são processados em memória, sem gravação. O texto pode ficar temporariamente em memória para confirmação ou contexto.
- Só o offset operacional é persistido, sem conteúdo ou identificação de usuários. Isso reduz reprocessamento após reinício, mas não garante entrega exatamente uma vez.
- Token não é registrado em logs, argumentos de processo ou pacote. DPAPI não protege contra programas maliciosos rodando como o mesmo usuário.
- Links recebidos não são acessados. O bot não detecta clonagem de voz, não confirma remetente e não certifica sites.
- Falhas transitórias recebem espera progressiva. HTTP 429 respeita a espera informada, limitada a uma hora. Erros permanentes ou conflitos encerram o processo; o supervisor limita reinícios rápidos.

## Hospedagem e referências

O serviço systemd está preparado, mas não foi publicado. Veja [HOSPEDAGEM.md](HOSPEDAGEM.md). Execução local continua dependendo deste computador ligado.

Os PDFs fornecidos orientam funcionalidades, pesos e prevenção. Notícias e estatísticas não foram apresentadas como dados atuais verificados; os PDFs não são redistribuídos.

Fontes técnicas: [Telegram Bot API](https://core.telegram.org/bots/api), [RapidOCR](https://github.com/RapidAI/RapidOCR), [faster-whisper](https://github.com/SYSTRAN/faster-whisper). PyAV foi fixado devido à [incompatibilidade documentada com faster-whisper 1.2.1](https://github.com/SYSTRAN/faster-whisper/issues/1589).
