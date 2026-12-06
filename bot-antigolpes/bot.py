"""Bot Telegram via HTTPS e long polling, sem dependências externas."""
import argparse
import json
import os
import socket
import time
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from analyzer import analyze, format_analysis
from conversation import Conversation
from media import MAX_BYTES, MediaError, MediaProcessor

HELP = ('Envie ou encaminhe o texto suspeito nesta conversa. Eu informo o nível de risco e o tipo de golpe.\n\n'
        'Também aceito fotos e áudios (até 2 minutos e 10 MB). Você confere o texto extraído antes da análise.\n\n'
        '/ajuda — como usar\n/sobre — objetivo do bot\n/como_funciona — como a análise é feita\n'
        '/privacidade — uso dos dados\n/contexto — esclarecer mensagem ambígua\n/cancelar — descartar conteúdo pendente\n\n'
        'Antes de enviar, remova senhas, códigos e dados pessoais.')
PRIVACY = ('Nada é gravado: a análise usa apenas a memória e o texto pendente expira em 10 minutos (/cancelar o descarta). '
           'Fotos e áudios são processados localmente, sem serviços remotos de IA. '
           'Os logs não registram conteúdo, usuários ou token. '
           'As mensagens passam pelo Telegram e seguem as regras da plataforma. '
           'Nunca envie senhas ou códigos de confirmação.')
COMMANDS = [
    {'command': 'start', 'description': 'Boas-vindas'},
    {'command': 'ajuda', 'description': 'Como usar'},
    {'command': 'sobre', 'description': 'Objetivo do bot'},
    {'command': 'como_funciona', 'description': 'Como a análise funciona'},
    {'command': 'privacidade', 'description': 'Uso dos dados'},
    {'command': 'contexto', 'description': 'Esclarecer uma mensagem ambígua'},
    {'command': 'confirmar', 'description': 'Confirmar texto extraído'},
    {'command': 'editar', 'description': 'Corrigir texto extraído'},
    {'command': 'cancelar', 'description': 'Descartar conteúdo pendente'},
]


class TelegramError(Exception):
    def __init__(self, code=0, retry_after=0):
        self.code = code
        self.retry_after = min(max(int(retry_after), 0), 3600)
        messages = {401: 'Token inválido. Confira TELEGRAM_BOT_TOKEN.',
                    403: 'O bot não pode responder nesta conversa.',
                    409: 'Conflito: confira se outro processo ou webhook usa este bot.',
                    429: 'Limite temporário de requisições ao Telegram.'}
        super().__init__(messages.get(code, f'Falha de comunicação com Telegram (código {code}).'))


class TelegramClient:
    def __init__(self, token):
        self._base = f'https://api.telegram.org/bot{token}/'
        self._files = f'https://api.telegram.org/file/bot{token}/'

    def download_file(self, file_path):
        if not isinstance(file_path, str) or not re.fullmatch(r'[A-Za-z0-9_/-]+\.[A-Za-z0-9]+', file_path) or '..' in file_path:
            raise MediaError('Caminho de arquivo inválido retornado pelo Telegram.')
        try:
            with urlopen(self._files + file_path, timeout=45) as response:
                data = response.read(MAX_BYTES + 1)
        except (OSError, ValueError):
            raise MediaError('Não foi possível baixar o arquivo do Telegram. Tente enviá-lo novamente.') from None
        if len(data) > MAX_BYTES:
            raise MediaError('O arquivo excedeu o limite de 10 MB.')
        return data

    def call(self, method, **params):
        request = Request(self._base + method, data=json.dumps(params).encode('utf-8'),
                          headers={'Content-Type': 'application/json'}, method='POST')
        try:
            with urlopen(request, timeout=max(15, params.get('timeout', 0) + 10)) as response:
                payload = json.loads(response.read())
        except HTTPError as exc:
            retry_after = 0
            if exc.code == 429:
                try:
                    retry_after = json.loads(exc.read()).get('parameters', {}).get('retry_after', 5)
                except (ValueError, OSError, AttributeError):
                    retry_after = 5
            raise TelegramError(exc.code, retry_after) from None
        except (URLError, OSError, socket.timeout, ValueError):
            raise TelegramError() from None
        if not payload.get('ok'):
            raise TelegramError(payload.get('error_code', 0), payload.get('parameters', {}).get('retry_after', 0))
        return payload['result']


def build_reply(message):
    text = message.get('text') or message.get('caption')
    if not text:
        return 'Analiso texto, foto ou áudio. Para outros arquivos, copie ou transcreva o trecho suspeito.'
    if message.get('text', '').startswith('/'):
        command = text.split()[0].split('@')[0].lower()
        replies = {
            '/start': 'Olá! Sou o bot de orientação contra golpes.\n\n' + HELP,
            '/ajuda': HELP, '/help': HELP,
            '/sobre': 'Projeto educativo sobre golpes e fraudes. Analisa sinais no texto e orienta a checagem por canais oficiais. '
                      'Não confirma identidades nem substitui uma investigação.',
            '/como_funciona': 'Procuro no texto sinais típicos de oito tipos de golpe. Quanto mais sinais combinados, maior o risco: '
                              'Baixo, Moderado ou Alto. Sem nenhum sinal, o resultado é Inconclusivo, o que não significa que a mensagem seja segura. '
                              'Os níveis são uma estimativa por regras, não uma probabilidade.',
            '/privacidade': PRIVACY,
        }
        return replies.get(command, 'Comando não reconhecido. Use /ajuda ou envie o texto suspeito.')
    if not text.strip():
        return 'Envie um texto não vazio para análise.'
    reply = format_analysis(analyze(text))
    return ('Analisei só a legenda; o arquivo não foi analisado.\n\n' + reply) if message.get('caption') and not message.get('text') else reply


def deliver_update(client, update, conversation=None, media=None):
    message = update.get('message')
    if not message or message.get('chat', {}).get('type') != 'private':
        return
    if not any(key in message for key in ('text', 'caption', 'voice', 'audio', 'photo', 'video', 'document', 'sticker', 'video_note', 'animation')):
        return
    user = message['chat']['id']
    def send(text):
        client.call('sendMessage', chat_id=user, text=text, link_preview_options={'is_disabled': True})
    if conversation is None:
        send(build_reply(message))
        return
    text = message.get('text', '')
    command = text.split()[0].split('@')[0].lower() if text else ''
    if command in ('/start', '/ajuda', '/help', '/sobre', '/como_funciona', '/privacidade'):
        if command == '/start':
            conversation.pending.pop(user, None)
        send(build_reply(message))
    elif text:
        reply = conversation.reply(user, text)
        send(reply if reply is not None else build_reply(message))
    else:
        send('Extraindo o texto, aguarde um instante…')
        try:
            extracted = media.extract(client, message)
            caption = message.get('caption', '')
            if caption:
                extracted = caption + '\n\n' + extracted
            send(conversation.extracted(user, extracted))
        except MediaError as exc:
            send(str(exc))


def load_offset(path):
    if not path:
        return 0
    try:
        return max(0, int(Path(path).read_text(encoding='ascii').strip()))
    except (OSError, ValueError):
        return 0


def save_offset(path, offset):
    if path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_suffix('.tmp')
        temporary.write_text(str(offset), encoding='ascii')
        temporary.replace(target)


def save_health():
    path = os.environ.get('BOT_HEALTH_FILE')
    if path:
        try:
            target = Path(path)
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps({'pid': os.getpid(), 'last_poll': time.time(), 'version': 2}), encoding='ascii')
            temporary.replace(target)
        except OSError:
            pass


def run(client):
    client.call('getMe')
    if client.call('getWebhookInfo').get('url'):
        raise TelegramError(409)
    client.call('setMyCommands', commands=COMMANDS)
    print('Bot iniciado. Use Ctrl+C para encerrar. Nenhuma mensagem será gravada pelo programa.')
    state_path = os.environ.get('BOT_OFFSET_FILE')
    offset = load_offset(state_path)
    conversation = Conversation()
    media = MediaProcessor()
    save_health()
    backoff = 2
    while True:
        try:
            updates = client.call('getUpdates', offset=offset, timeout=30, allowed_updates=['message'])
            save_health()
            conversation._prune()
            for update in updates:
                try:
                    deliver_update(client, update, conversation, media)
                except TelegramError as exc:
                    if exc.code not in (400, 403):
                        raise
                    print('Não foi possível responder a uma mensagem; continuando.')
                offset = update['update_id'] + 1
                try:
                    save_offset(state_path, offset)
                except OSError:
                    print('Não foi possível salvar o offset técnico. Nenhuma mensagem foi gravada.')
            backoff = 2
        except TelegramError as exc:
            if exc.code in (401, 404, 409):
                raise
            print(str(exc))
            time.sleep(max(backoff, exc.retry_after))
            backoff = min(backoff * 2, 60)


def main():
    parser = argparse.ArgumentParser(description='Bot educativo antigolpes para Telegram.')
    parser.add_argument('--analisar', metavar='TEXTO', help='Teste local sem token ou conexão com Telegram')
    args = parser.parse_args()
    if args.analisar is not None:
        try:
            print(format_analysis(analyze(args.analisar)))
        except ValueError as exc:
            parser.error(str(exc))
        return 0
    token = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
    if not token:
        print('Defina TELEGRAM_BOT_TOKEN com o token do BotFather. Consulte README.md.')
        return 1
    try:
        run(TelegramClient(token))
    except KeyboardInterrupt:
        print('\nBot encerrado.')
    except TelegramError as exc:
        print(str(exc))
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
