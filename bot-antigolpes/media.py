"""OCR e transcrição no computador do operador, sem serviço de inferência remoto."""
import io
import os

MAX_BYTES = 10 * 1024 * 1024
MAX_SECONDS = 120
MAX_PIXELS = 16_000_000


class MediaError(Exception):
    pass


class MediaProcessor:
    def __init__(self):
        self._ocr = None
        self._whisper = None

    def extract(self, client, message):
        kind = None
        if message.get('photo'):
            media = message['photo'][-1]
            kind = 'image'
        elif message.get('voice') or message.get('audio'):
            media = message.get('voice') or message['audio']
            kind = 'audio'
        elif message.get('document'):
            media = message['document']
            mime = media.get('mime_type', '')
            if mime in ('image/png', 'image/jpeg', 'image/webp'):
                kind = 'image'
            elif mime in ('audio/ogg', 'audio/mpeg', 'audio/wav', 'audio/x-wav', 'audio/mp4'):
                kind = 'audio'
        if not kind:
            raise MediaError('Envie foto, imagem PNG/JPEG/WebP ou áudio. Outros documentos exigem copiar o texto.')
        if media.get('file_size', 0) > MAX_BYTES:
            raise MediaError('O limite por arquivo é 10 MB. Envie um arquivo menor.')
        if kind == 'audio' and media.get('duration', 0) > MAX_SECONDS:
            raise MediaError('O áudio deve ter até 2 minutos. Recorte o trecho suspeito.')
        metadata = client.call('getFile', file_id=media['file_id'])
        if metadata.get('file_size', 0) > MAX_BYTES:
            raise MediaError('O limite por arquivo é 10 MB.')
        data = client.download_file(metadata['file_path'])
        if len(data) > MAX_BYTES:
            raise MediaError('O arquivo excedeu o limite de 10 MB.')
        try:
            return self.image_text(data) if kind == 'image' else self.audio_text(data)
        except MediaError:
            raise
        except ImportError:
            raise MediaError('O recurso de mídia ainda não está instalado. Envie o texto ou avise o responsável pelo bot.') from None
        except Exception:
            raise MediaError('Não consegui ler esse arquivo. Envie uma imagem nítida, áudio legível ou transcreva o trecho.') from None

    def image_text(self, data):
        from PIL import Image, ImageOps
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise MediaError('A imagem deve ter até 16 milhões de pixels.')
            image = ImageOps.exif_transpose(image).convert('RGB')
            array = np.array(image)[:, :, ::-1].copy()
        if self._ocr is None:
            self._ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
        results, _ = self._ocr(array)
        return '\n'.join(row[1] for row in (results or []) if row[2] >= 0.4).strip()

    def audio_text(self, data):
        import av
        import numpy as np
        from faster_whisper import WhisperModel
        with av.open(io.BytesIO(data)) as container:
            if container.duration and container.duration / av.time_base > MAX_SECONDS:
                raise MediaError('O áudio deve ter até 2 minutos.')
            # Medir também os frames: cabeçalhos podem não informar a duração real.
            resampler = av.AudioResampler(format='s16', layout='mono', rate=16000)
            chunks = []
            samples = 0
            for frame in container.decode(audio=0):
                for converted in resampler.resample(frame):
                    values = converted.to_ndarray().flatten()
                    samples += len(values)
                    if samples > MAX_SECONDS * 16000:
                        raise MediaError('O áudio deve ter até 2 minutos.')
                    chunks.append(values)
            for converted in resampler.resample(None):
                values = converted.to_ndarray().flatten()
                samples += len(values)
                if samples > MAX_SECONDS * 16000:
                    raise MediaError('O áudio deve ter até 2 minutos.')
                chunks.append(values)
            if not chunks:
                return ''
            audio = np.concatenate(chunks).astype(np.float32) / 32768.0
        model_dir = os.environ.get('BOT_MODEL_DIR')
        if not model_dir:
            raise MediaError('Modelo de áudio não configurado. Execute preparar_midias.py antes de iniciar.')
        if self._whisper is None:
            # Somente modelo local; nunca baixar modelos durante uma mensagem de usuário.
            self._whisper = WhisperModel(model_dir, device='cpu', compute_type='int8', cpu_threads=2,
                                         local_files_only=True)
        segments, info = self._whisper.transcribe(audio, beam_size=3, vad_filter=True)
        if info.duration > MAX_SECONDS:
            raise MediaError('O áudio deve ter até 2 minutos.')
        return ' '.join(segment.text.strip() for segment in segments).strip()
