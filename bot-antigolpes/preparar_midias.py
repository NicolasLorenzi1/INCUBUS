"""Preparação explícita: baixar modelo público; não enviar conteúdo do usuário."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--destino', required=True)
    args = parser.parse_args()
    from huggingface_hub import snapshot_download
    from faster_whisper import WhisperModel
    from rapidocr_onnxruntime import RapidOCR
    destination = Path(args.destino).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    snapshot_download('Systran/faster-whisper-base', local_dir=str(destination),
                      allow_patterns=['config.json', 'model.bin', 'tokenizer.json', 'vocabulary.txt', 'preprocessor_config.json'])
    WhisperModel(str(destination), device='cpu', compute_type='int8', local_files_only=True, cpu_threads=2)
    RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
    print('Modelos locais de áudio e OCR carregados com sucesso.')


if __name__ == '__main__':
    main()
