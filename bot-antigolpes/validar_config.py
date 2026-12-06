"""Checagem de credencial; nunca inclui segredo em erro ou argumento de processo."""
import os

from bot import TelegramClient, TelegramError


def main():
    try:
        client = TelegramClient(os.environ['TELEGRAM_BOT_TOKEN'])
        client.call('getMe')
        if client.call('getWebhookInfo').get('url'):
            print('Webhook ativo. A configuração existente não foi alterada.')
            return 1
    except (TelegramError, KeyError, ValueError):
        print('Não foi possível validar o token ou a conexão.')
        return 1
    print('Token e modo de conexão conferidos.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
