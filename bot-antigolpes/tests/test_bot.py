import unittest
from unittest.mock import patch

from bot import TelegramClient, TelegramError, build_reply, deliver_update


class BotTests(unittest.TestCase):
    def test_commands(self):
        for command in ['/start', '/ajuda', '/sobre', '/privacidade', '/como_funciona', '/start@meubot']:
            with self.subTest(command=command):
                self.assertIsInstance(build_reply({'text': command}), str)
        self.assertIn('Comando', build_reply({'text': '/inexistente'}))

    def test_message_and_caption(self):
        self.assertIn('Risco:', build_reply({'text': 'prêmio pix urgente'}))
        reply = build_reply({'caption': 'prêmio pix urgente', 'photo': [{}]})
        self.assertIn('legenda', reply)
        self.assertIn('Risco:', reply)

    def test_media_without_text(self):
        self.assertIn('transcreva', build_reply({'voice': {'file_id': 'x'}}))

    def test_groups_are_ignored(self):
        client = unittest.mock.Mock()
        deliver_update(client, {'message': {'chat': {'id': -1, 'type': 'group'}, 'text': 'pix'}})
        client.call.assert_not_called()

    def test_private_message_sends_reply_without_link_preview(self):
        client = unittest.mock.Mock()
        deliver_update(client, {'message': {'chat': {'id': 1, 'type': 'private'}, 'message_id': 4, 'text': 'prêmio pix'}})
        args = client.call.call_args
        self.assertEqual(args.args[0], 'sendMessage')
        self.assertTrue(args.kwargs['link_preview_options']['is_disabled'])
        self.assertEqual(args.kwargs['chat_id'], 1)

    def test_service_messages_ignored(self):
        client = unittest.mock.Mock()
        deliver_update(client, {'message': {'chat': {'id': 1, 'type': 'private'}, 'new_chat_members': []}})
        client.call.assert_not_called()

    def test_token_not_in_transport_errors(self):
        client = TelegramClient('123:secret')
        with patch('bot.urlopen', side_effect=OSError('https://api.telegram.org/bot123:secret/getMe')):
            with self.assertRaises(TelegramError) as caught:
                client.call('getMe')
        self.assertNotIn('secret', str(caught.exception))

    def test_api_payload_and_timeout(self):
        client = TelegramClient('123:secret')
        with patch('bot.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = b'{"ok":true,"result":[]}'
            self.assertEqual(client.call('getUpdates', timeout=30, allowed_updates=['message']), [])
            import json
            body = json.loads(request.call_args.args[0].data)
            self.assertEqual(body['timeout'], 30)
            self.assertGreater(request.call_args.kwargs['timeout'], 30)


if __name__ == '__main__':
    unittest.main()
