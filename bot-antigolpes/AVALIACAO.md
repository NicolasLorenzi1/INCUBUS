# Avaliação do bot — conjunto sintético

Mensagens fictícias escritas para este projeto. Não são relatos de usuários ou mensagens reais. O resultado não mede a probabilidade de fraude e não comprova eficácia em produção.

Critério binário: pontuação ≥ 4 é alerta; abaixo disso é ausência de alerta. Os 16 exemplos de regressão não entram nas métricas abaixo. As faixas não foram ajustadas com o conjunto de avaliação.

Conjunto de avaliação: 32 mensagens.

| Medida | Resultado |
| --- | --- |
| Acerto binário | 84.4% |
| Precisão dos alertas | 76.2% |
| Detecção dos exemplos de golpe | 100.0% |
| Falsos positivos | 5 |
| Falsos negativos | 0 |
| Tipo esperado entre as sugestões | 16/16 |

## Casos classificados incorretamente

- L13: esperado legitimate, resultado Moderado, 4 pontos.
- L14: esperado legitimate, resultado Alto, 8 pontos.
- L15: esperado legitimate, resultado Moderado, 7 pontos.
- L19: esperado legitimate, resultado Moderado, 6 pontos.
- L23: esperado legitimate, resultado Moderado, 4 pontos.

## Interpretação e próximo passo

Mensagens legítimas podem conter características de golpes; um alerta não acusa o remetente. Os pesos do PDF foram preservados. Antes de alterar faixas ou alegar validação estatística, é necessário um conjunto independente, maior e representativo, com rótulos revisados por pessoas, consentimento e remoção de dados pessoais. Não há coleta automática para isso.

Reproduzir: `python evaluate.py`. Dados e divisões disponíveis em `evaluation.json`.
