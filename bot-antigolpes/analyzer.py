"""Análise heurística local. A pontuação não é uma probabilidade de fraude."""
import json
import re
import unicodedata
from pathlib import Path

RULES = json.loads(Path(__file__).with_name('rules.json').read_text(encoding='utf-8'))
FEATURES = [(feature, re.compile(feature['pattern'])) for feature in RULES['features']]

GUIDANCE = {
    'Falso Familiar': 'Ligue para o familiar pelo número que você já conhecia. Confirme o pedido por outro canal antes de transferir.',
    'Falso Banco': 'Abra o aplicativo oficial ou procure o contato do banco no cartão. Não informe senhas ou códigos nem instale aplicativos por solicitação recebida.',
    'Falso Advogado': 'Confirme a cobrança com seu advogado pelo contato do contrato ou pessoalmente. Verifique o titular da conta antes de qualquer pagamento.',
    'Falsa Audiência': 'Confirme a comunicação diretamente com o tribunal ou com seu advogado por um contato conhecido antes de pagar taxas ou acessar links.',
    'Golpe INSS': 'Confira a solicitação no Meu INSS ou na Central 135. Não envie documentos ou pagamentos ao contato sem confirmar sua identidade.',
    'Falso Prêmio': 'Confirme o regulamento e o organizador por um canal independente. Desconfie de cobranças antecipadas para receber prêmios.',
    'Investimento': 'Pesquise a empresa e os responsáveis fora dos links e depoimentos recebidos. Desconfie de lucro garantido e pressão para investir.',
    'Falso Site': 'Digite o endereço oficial no navegador. Confira o domínio e o destinatário antes de informar dados ou pagar uma fatura.',
}


def normalize(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.casefold()) if not unicodedata.combining(c))


def risk_level(score):
    if score == 0:
        return 'Inconclusivo'
    if score >= RULES['thresholds']['high']:
        return 'Alto'
    if score >= RULES['thresholds']['moderate']:
        return 'Moderado'
    return 'Baixo'


def preventive(clause):
    """Escopo conservador por oração; não trata toda negação como orientação."""
    return bool(re.search(
        r'\b(?:nunca|jamais|nao)\s+(?:(?:deve|devem|se deve|se)\s+)?'
        r'(?:inform\w*|compartilh\w*|envi\w*|mand\w*|fac\w*|fazer|pag\w*|transfer\w*|cliqu\w*|clicar|fornec\w*|instal\w*|ped\w*|solicit\w*)\b'
        r'|\b(?:dica de seguranca|orientacao preventiva|alerta de golpe|cuidado com|desconfie de|evite clicar)\b', clause))


def analyze(text, facts=None):
    if not isinstance(text, str) or not text.strip():
        raise ValueError('Envie um texto não vazio.')
    normalized = normalize(text)
    # Separar pedidos positivos após uma recomendação evita suprimir a mensagem inteira.
    clauses = re.split(r'[.!?;\n,]+\s*|\b(?:mas|porem)\b|\be\s+(?=(?:faca|envie|mande|pague|clique|informe)\b)', normalized)
    active = [clause for clause in clauses if not preventive(clause)]
    excluded = [clause for clause in clauses if preventive(clause)]
    matched = [feature for feature, pattern in FEATURES if any(pattern.search(clause) for clause in active)]
    ignored = [feature['label'] for feature, pattern in FEATURES
               if feature not in matched and any(pattern.search(clause) for clause in excluded)]
    facts = facts or {}
    if facts.get('unknown_number') is True:
        unknown = next(feature for feature, _ in FEATURES if feature['label'] == 'Número desconhecido')
        if unknown not in matched:
            matched.append(unknown)
    categories = RULES['categories']
    scores = {name: sum(feature['weights'][i] for feature in matched) for i, name in enumerate(categories)}
    maximum = max(scores.values())
    types = [name for i, name in enumerate(categories) if maximum > 0 and scores[name] == maximum
             and any(feature['specific'] and feature['weights'][i] > 0 for feature in matched)]
    questions = []
    if maximum and not types:
        questions = ['Você já conhecia esse número?', 'Estão cobrando para liberar dinheiro ou um prêmio?']
    return {'scores': scores, 'score': maximum, 'risk': risk_level(maximum), 'types': types,
            'evidence': [feature['label'] for feature in matched], 'ignored': ignored,
            'details': [{'label': feature['label'], 'weights': dict(zip(categories, feature['weights']))} for feature in matched],
            'questions': questions, 'facts': facts}


# Ícone ao lado do nível de risco, para leitura rápida no Telegram.
LEVEL_ICON = {'Alto': '🔴', 'Moderado': '🟠', 'Baixo': '🟡', 'Inconclusivo': '⚪'}

# Coloque False para a resposta mostrar somente o nível e o tipo de golpe.
SHOW_GUIDANCE = True


def format_analysis(result):
    """Resposta curta: nível, tipo de golpe e uma orientação. A pontuação não é exibida."""
    types = result['types']
    risk = result['risk']
    lines = [f"{LEVEL_ICON.get(risk, '')} Risco: {risk}".strip(),
             'Tipo de golpe: ' + (' / '.join(types) if types else 'não identificado')]
    if SHOW_GUIDANCE:
        lines.append('')
        if types:
            lines.extend(f'👉 {GUIDANCE[name]}' for name in types[:2])
            if len(types) > 2:
                lines.append('Confirme os demais pedidos com os canais oficiais antes de agir.')
        else:
            lines.append('👉 Confirme a identidade de quem enviou por um contato conhecido antes de pagar, clicar ou compartilhar dados.')
        if result['facts'].get('advance_fee'):
            lines.append('Você informou cobrança antecipada: confirme por um canal independente antes de pagar.')
    if result['questions']:
        lines.append('\nFaltou contexto. Use /contexto para responder duas perguntas rápidas.')
    if risk == 'Inconclusivo':
        lines.append('\nNenhum sinal de golpe encontrado, mas isso não garante que a mensagem seja segura.')
    else:
        lines.append('\nAnálise automática, sem garantia.')
    return '\n'.join(lines)
