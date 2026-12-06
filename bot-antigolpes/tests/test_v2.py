import io
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from analyzer import analyze, format_analysis


class ContextTests(unittest.TestCase):
    def test_preventive_advice(self):
        for text in ['Nunca informe sua senha.', 'Não faça PIX para receber prêmio.',
                     'Dica de segurança: não clique aqui em mensagens suspeitas.',
                     'O banco nunca pede sua senha ou código de segurança.']:
            with self.subTest(text=text):
                result = analyze(text)
                self.assertEqual(result['score'], 0)
                self.assertTrue(result['ignored'])

    def test_positive_request_after_warning_is_still_scored(self):
        for text in ['Nunca informe senha, mas faça PIX urgente para receber seu prêmio.',
                     'Não conte para ninguém. Troquei de número, sou seu filho, faça PIX urgente.',
                     'Não informe sua senha e faça PIX urgente.']:
            with self.subTest(text=text):
                self.assertGreaterEqual(analyze(text)['score'], 4)

    def test_negative_prize_pressure_is_not_prevention(self):
        self.assertGreaterEqual(analyze('Não perca seu prêmio! Você ganhou, faça PIX agora.')['score'], 8)

    def test_weights_are_explained(self):
        result = analyze('Troquei de número, pix urgente')
        self.assertEqual(sum(item['weights']['Falso Familiar'] for item in result['details']), result['score'])
        self.assertNotIn('+3', format_analysis(result))
        self.assertNotIn('Pontuação', format_analysis(result))

    def test_generic_messages_offer_questions(self):
        self.assertTrue(analyze('PIX urgente, preciso de dinheiro')['questions'])


class ConversationTests(unittest.TestCase):
    def setUp(self):
        from conversation import Conversation
        self.conversation = Conversation()

    def test_media_waits_for_confirmation(self):
        reply = self.conversation.extracted(1, 'Troquei de número, PIX urgente')
        self.assertIn('/confirmar', reply)
        self.assertNotIn('Risco:', reply)
        self.assertIn('Risco:', self.conversation.reply(1, '/confirmar'))

    def test_cancel_and_user_isolation(self):
        self.conversation.extracted(1, 'senha pix')
        self.assertNotIn('Risco:', self.conversation.reply(2, '/confirmar'))
        self.conversation.reply(1, '/cancelar')
        self.assertNotIn('Risco:', self.conversation.reply(1, '/confirmar'))

    def test_edit(self):
        self.conversation.extracted(1, 'senha pix')
        self.conversation.reply(1, '/editar')
        reply = self.conversation.reply(1, 'Nunca informe senha.')
        self.assertIn('/confirmar', reply)
        self.assertIn('Inconclusivo', self.conversation.reply(1, '/confirmar'))

    def test_expiration(self):
        with patch('conversation.time.monotonic', return_value=0):
            self.conversation.extracted(1, 'senha pix')
        with patch('conversation.time.monotonic', return_value=1000):
            self.assertNotIn('Risco:', self.conversation.reply(1, '/confirmar'))

    def test_context_requires_answers_and_does_not_claim_identity(self):
        reply = self.conversation.reply(1, 'PIX urgente, preciso de dinheiro')
        self.assertIn('/contexto', reply)
        self.assertIn('número', self.conversation.reply(1, '/contexto'))
        self.assertIn('liberar', self.conversation.reply(1, 'não'))
        final = self.conversation.reply(1, 'sim')
        self.assertIn('não confirma', final)

    def test_bounded_state(self):
        for user in range(200):
            self.conversation.extracted(user, 'pix')
        self.assertLessEqual(len(self.conversation.pending), 128)


class MediaTests(unittest.TestCase):
    def test_file_path_is_restricted(self):
        from bot import TelegramClient
        from media import MediaError
        client = TelegramClient('123:secret')
        for path in ['../secret', 'https://evil.invalid/a', '//evil.invalid/a', 'a\\b']:
            with self.subTest(path=path), self.assertRaises(MediaError):
                client.download_file(path)

    def test_limits_before_download(self):
        from media import MediaProcessor, MediaError
        client = Mock()
        processor = MediaProcessor()
        with self.assertRaises(MediaError):
            processor.extract(client, {'voice': {'file_id': 'x', 'duration': 121}})
        with self.assertRaises(MediaError):
            processor.extract(client, {'document': {'file_id': 'x', 'file_size': 12_000_000, 'mime_type': 'image/png'}})
        client.call.assert_not_called()

    def test_photo_reaches_ocr_without_saving_message(self):
        from media import MediaProcessor
        client = Mock()
        client.call.return_value = {'file_path': 'photos/file.jpg', 'file_size': 100}
        client.download_file.return_value = b'fakeimage'
        processor = MediaProcessor()
        with patch.object(processor, 'image_text', return_value='PIX urgente'):
            self.assertEqual(processor.extract(client, {'photo': [{'file_id': 'x', 'file_size': 100}]}), 'PIX urgente')

    def test_download_size_limit(self):
        from bot import TelegramClient
        from media import MAX_BYTES, MediaError
        client = TelegramClient('123:secret')
        with patch('bot.urlopen') as request:
            request.return_value.__enter__.return_value.read.return_value = b'x' * (MAX_BYTES + 1)
            with self.assertRaises(MediaError):
                client.download_file('photos/file.jpg')
            request.return_value.__enter__.return_value.read.assert_called_once_with(MAX_BYTES + 1)

    def test_binary_download_errors_do_not_expose_secret(self):
        from bot import TelegramClient
        from media import MediaError
        with patch('bot.urlopen', side_effect=OSError('secret authenticated url')):
            with self.assertRaises(MediaError) as error:
                TelegramClient('123:secret').download_file('photos/file.jpg')
        self.assertNotIn('secret', str(error.exception))


class RuntimeTests(unittest.TestCase):
    def test_offset_round_trip(self):
        from bot import load_offset, save_offset
        with tempfile.TemporaryDirectory() as folder:
            path = str(Path(folder) / 'offset.txt')
            self.assertEqual(load_offset(path), 0)
            save_offset(path, 123)
            self.assertEqual(load_offset(path), 123)
            self.assertEqual(Path(path).read_text(), '123')

    def test_media_delivery_has_confirmation(self):
        from bot import deliver_update
        from conversation import Conversation
        client, processor = Mock(), Mock()
        processor.extract.return_value = 'premio pix'
        deliver_update(client, {'message': {'chat': {'id': 1, 'type': 'private'}, 'photo': [{'file_id': 'x'}]}}, Conversation(), processor)
        last_text = client.call.call_args.kwargs['text']
        self.assertIn('/confirmar', last_text)
        self.assertNotIn('Risco:', last_text)

    def test_evaluation_metrics(self):
        from evaluate import evaluate
        counts, _ = evaluate([{'id': 'x', 'label': 'legitimate', 'text': 'Nunca informe senha.'},
                              {'id': 'y', 'label': 'fraud', 'type': 'Falso Prêmio', 'text': 'Prêmio sorteio pix urgente.'}])
        self.assertEqual(counts['tp'], 1)
        self.assertEqual(counts['tn'], 1)


if __name__ == '__main__':
    unittest.main()
