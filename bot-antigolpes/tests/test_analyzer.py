import unittest

from analyzer import analyze, format_analysis, risk_level


class AnalyzerTests(unittest.TestCase):
    def test_all_eight_categories(self):
        cases = {
            'Troquei de número, sou seu filho. Preciso de dinheiro urgente, faça um PIX.': 'Falso Familiar',
            'Banco: compra suspeita no cartão. Informe sua senha e código de segurança.': 'Falso Banco',
            'Sou seu advogado do escritório de advocacia. Indenização com taxa processual.': 'Falso Advogado',
            'Audiência do processo contra o INSS, com valor judicial.': 'Falsa Audiência',
            'INSS: aposentadoria e benefício.': 'Golpe INSS',
            'Você ganhou um prêmio no sorteio. Foi contemplado.': 'Falso Prêmio',
            'Investimento com lucro garantido e retorno garantido.': 'Investimento',
            'Clique aqui para segunda via da fatura e atualização cadastral: https://exemplo.invalid': 'Falso Site',
        }
        for text, expected in cases.items():
            with self.subTest(expected=expected):
                self.assertEqual(analyze(text)['types'], [expected])

    def test_exact_weights_and_single_count(self):
        result = analyze('PIX pix PIX! Urgência, troquei de número.')
        self.assertEqual(result['scores']['Falso Familiar'], 7)
        self.assertEqual(result['scores']['Falso Banco'], 4)
        self.assertEqual(result['score'], 7)

    def test_accents_and_case(self):
        self.assertEqual(analyze('PRÊMIO')['scores'], analyze('premio')['scores'])

    def test_no_substrings(self):
        self.assertEqual(analyze('O processo seletivo exige empenho, sem senhas extras.')['scores']['Falso Banco'], 0)
        self.assertEqual(analyze('pixar e bancorretor')['score'], 0)

    def test_generic_signals_do_not_invent_category(self):
        self.assertEqual(analyze('PIX urgente, preciso de dinheiro')['types'], [])
        self.assertGreater(analyze('PIX urgente, preciso de dinheiro')['score'], 0)

    def test_tie(self):
        self.assertEqual(analyze('prêmio investimento')['types'], ['Falso Prêmio', 'Investimento'])

    def test_risk_boundaries(self):
        for score, expected in [(0, 'Inconclusivo'), (1, 'Baixo'), (3, 'Baixo'), (4, 'Moderado'), (7, 'Moderado'), (8, 'Alto')]:
            self.assertEqual(risk_level(score), expected)

    def test_no_evidence_is_not_safe(self):
        response = format_analysis(analyze('Bom dia, tudo bem?'))
        self.assertIn('não garante', response)
        self.assertIn('Inconclusivo', response)

    def test_output_shows_only_level_and_type_without_echoing_text(self):
        response = format_analysis(analyze('Meu segredo 123456. Troquei de número, pix urgente'))
        self.assertIn('Risco: Moderado', response)
        self.assertIn('Tipo de golpe: Falso Familiar', response)
        for hidden in ('pontos', 'Pontuação', 'Motivos', 'Troquei de número', '123456'):
            self.assertNotIn(hidden, response)
        self.assertLess(len(response), 600)

    def test_empty_message(self):
        with self.assertRaises(ValueError):
            analyze('  ')


if __name__ == '__main__':
    unittest.main()
