"""Avaliação reprodutível com mensagens fictícias. Não valida risco no mundo real."""
import json
from pathlib import Path

from analyzer import analyze


def evaluate(records):
    counts = dict(tp=0, tn=0, fp=0, fn=0, type_correct=0, type_total=0)
    failures = []
    for record in records:
        result = analyze(record['text'])
        predicted = result['score'] >= 4
        expected = record['label'] == 'fraud'
        key = ('tp' if predicted else 'fn') if expected else ('fp' if predicted else 'tn')
        counts[key] += 1
        if expected:
            counts['type_total'] += 1
            counts['type_correct'] += record['type'] in result['types']
        if predicted != expected:
            failures.append({'id': record['id'], 'expected': record['label'], 'risk': result['risk'], 'score': result['score']})
    total = len(records)
    counts['total'] = total
    counts['precision'] = counts['tp'] / max(1, counts['tp'] + counts['fp'])
    counts['recall'] = counts['tp'] / max(1, counts['tp'] + counts['fn'])
    counts['accuracy'] = (counts['tp'] + counts['tn']) / max(1, total)
    return counts, failures


def main():
    root = Path(__file__).parent
    data = json.loads((root / 'evaluation.json').read_text(encoding='utf-8'))
    records = [record for record in data['records'] if record['split'] == 'evaluation']
    counts, failures = evaluate(records)
    lines = ['# Avaliação do bot — conjunto sintético', '',
             'Mensagens fictícias escritas para este projeto. Não são relatos de usuários ou mensagens reais. '
             'O resultado não mede a probabilidade de fraude e não comprova eficácia em produção.', '',
             'Critério binário: pontuação ≥ 4 é alerta; abaixo disso é ausência de alerta. '
             'Os 16 exemplos de regressão não entram nas métricas abaixo. As faixas não foram ajustadas com o conjunto de avaliação.', '',
             f"Conjunto de avaliação: {counts['total']} mensagens.", '',
             '| Medida | Resultado |', '| --- | --- |',
             f"| Acerto binário | {counts['accuracy']:.1%} |",
             f"| Precisão dos alertas | {counts['precision']:.1%} |",
             f"| Detecção dos exemplos de golpe | {counts['recall']:.1%} |",
             f"| Falsos positivos | {counts['fp']} |", f"| Falsos negativos | {counts['fn']} |",
             f"| Tipo esperado entre as sugestões | {counts['type_correct']}/{counts['type_total']} |", '',
             '## Casos classificados incorretamente', '']
    lines.extend(f"- {row['id']}: esperado {row['expected']}, resultado {row['risk']}, {row['score']} pontos." for row in failures)
    if not failures:
        lines.append('Nenhum neste conjunto pequeno.')
    lines.extend(['', '## Interpretação e próximo passo', '',
                  'Mensagens legítimas podem conter características de golpes; um alerta não acusa o remetente. '
                  'Os pesos do PDF foram preservados. Antes de alterar faixas ou alegar validação estatística, '
                  'é necessário um conjunto independente, maior e representativo, com rótulos revisados por pessoas, '
                  'consentimento e remoção de dados pessoais. Não há coleta automática para isso.', '',
                  'Reproduzir: `python evaluate.py`. Dados e divisões disponíveis em `evaluation.json`.'])
    (root / 'AVALIACAO.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps(counts, ensure_ascii=False))


if __name__ == '__main__':
    main()
