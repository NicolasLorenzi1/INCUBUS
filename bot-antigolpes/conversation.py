"""Estado transitório, limitado e sem histórico em disco."""
import time
from collections import OrderedDict

from analyzer import analyze, format_analysis, normalize

MAX_TEXT = 12000


class Conversation:
    def __init__(self, ttl=600, capacity=128):
        self.ttl = ttl
        self.capacity = capacity
        self.pending = OrderedDict()

    def _prune(self):
        now = time.monotonic()
        for key in list(self.pending):
            if now - self.pending[key]['at'] >= self.ttl:
                del self.pending[key]

    def _save(self, user, **values):
        self._prune()
        self.pending.pop(user, None)
        while len(self.pending) >= self.capacity:
            self.pending.popitem(last=False)
        self.pending[user] = dict(at=time.monotonic(), **values)

    def extracted(self, user, text):
        self.pending.pop(user, None)
        if not text.strip():
            return 'Não consegui extrair texto. Envie uma imagem mais nítida ou transcreva a mensagem.'
        if len(text) > MAX_TEXT:
            return 'O conteúdo extraído é longo demais. Envie um trecho menor para não perder partes da análise.'
        self._save(user, stage='confirm', text=text)
        preview = text[:2400]
        note = '\n[Prévia parcial; a confirmação analisa o texto completo.]' if len(text) > 2400 else ''
        return ('Texto extraído:\n\n' + preview + note +
                '\n\n/confirmar — analisar\n/editar — corrigir o texto\n/cancelar — descartar\n'
                '(expira em 10 minutos)')

    def reply(self, user, text):
        self._prune()
        command = text.strip().split('@')[0].lower()
        state = self.pending.get(user)
        if command == '/cancelar':
            self.pending.pop(user, None)
            return 'Descartado. Envie uma nova mensagem quando quiser.'
        if command == '/confirmar':
            if not state or state['stage'] != 'confirm':
                return 'Não há texto aguardando confirmação. Se o prazo expirou, envie a imagem ou o áudio novamente.'
            content = state['text']
            self.pending.pop(user, None)
            return self._analyze(user, content)
        if command == '/editar':
            if not state or state['stage'] != 'confirm':
                return 'Não há texto extraído para corrigir.'
            self._save(user, stage='edit', text='')
            return 'Envie o texto corrigido completo. Depois peço sua confirmação.'
        if command == '/contexto':
            if not state or state['stage'] != 'analyzed':
                return 'Primeiro envie o texto suspeito para análise.'
            self._save(user, stage='known_number', text=state['text'])
            return 'Você já conhecia esse número? Responda sim, não ou não sei.'
        if text.startswith('/'):
            return None
        if state and state['stage'] == 'edit':
            return self.extracted(user, text)
        if state and state['stage'] in ('known_number', 'fee'):
            answer = normalize(text.strip())
            if answer not in ('sim', 'nao', 'nao sei'):
                return 'Responda sim, não ou não sei (ou /cancelar para sair).'
            facts = state.get('facts', {})
            if state['stage'] == 'known_number':
                facts['unknown_number'] = answer == 'nao'
                self._save(user, stage='fee', text=state['text'], facts=facts)
                return 'Estão cobrando para liberar dinheiro ou um prêmio? Responda sim, não ou não sei.'
            facts['advance_fee'] = answer == 'sim'
            content = state['text']
            self.pending.pop(user, None)
            return format_analysis(analyze(content, facts)) + '\nSuas respostas ajudam a orientar, mas não confirmam quem é o contato.'
        if state and state['stage'] == 'confirm':
            return 'Há um texto pendente. Use /confirmar, /editar ou /cancelar antes de enviar outro.'
        return self._analyze(user, text)

    def _analyze(self, user, text):
        if len(text) > MAX_TEXT:
            return 'Envie um trecho de até 12.000 caracteres.'
        if not text.strip():
            return 'Envie um texto não vazio.'
        result = analyze(text)
        self.pending.pop(user, None)
        if result['questions']:
            self._save(user, stage='analyzed', text=text)
        return format_analysis(result)
