'\n=============================================================\n  TRANSCREVER — PYTHONFAZ MEDIA\n=============================================================\nTranscreve MP4, MP3 ou WAV da pasta input\\ para .txt.\n\nInput esperado em input\\:\n    *.mp4  /  *.mp3  /  *.wav\n\nOutput gerado em output\\:\n    [nome]_transcricao.txt\n=============================================================\n'

import os
import subprocess
import tempfile
from pathlib import Path

from validador import validar_para_transcrever, DIR_INPUT, DIR_OUTPUT

WHISPER_MODEL      = "small"   # tiny | base | small | medium | large
MOSTRAR_TIMESTAMPS = False     # True = inclui [hh:mm:ss] em cada trecho


def transcrever(arquivo: Path):
    import whisper

    print(f"\n  🔍 Transcrevendo: {arquivo.name}")
    print(f"  ⏳ Aguarde — modelo '{WHISPER_MODEL}' carregando...")

    # Extrai áudio temporário para o Whisper
    audio_temp = os.path.join(tempfile.gettempdir(), "media_trans_temp.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", str(arquivo),
        "-vn", "-ac", "1", "-ar", "16000",
        "-acodec", "pcm_s16le", audio_temp
    ], capture_output=True)

    model = whisper.load_model(WHISPER_MODEL)
    resultado = model.transcribe(audio_temp, language="pt", verbose=False)

    if os.path.exists(audio_temp):
        os.remove(audio_temp)

    if MOSTRAR_TIMESTAMPS:
        linhas = []
        for seg in resultado["segments"]:
            def fmt(s):
                h = int(s // 3600); m = int((s % 3600) // 60); sc = int(s % 60)
                return f"{h:02d}:{m:02d}:{sc:02d}"
            linhas.append(f"[{fmt(seg['start'])} → {fmt(seg['end'])}]  {seg['text'].strip()}")
        texto = "\n".join(linhas)
    else:
        texto = resultado["text"].strip()

    # Exibe preview
    print("\n  " + "─" * 50)
    print(texto[:500] + ("..." if len(texto) > 500 else ""))
    print("  " + "─" * 50)

    # Salva
    saida = DIR_OUTPUT / f"{arquivo.stem}_transcricao.txt"
    saida.write_text(texto, encoding="utf-8")
    print(f"\n  ✅ Salvo: {saida.name}")
    return str(saida)


def listar_arquivos() -> list[Path]:
    exts = (".mp4", ".mp3", ".wav")
    arquivos = sorted([f for f in DIR_INPUT.iterdir()
                       if f.is_file() and f.suffix.lower() in exts])
    if not arquivos:
        print("  ⚠️  Nenhum MP4/MP3/WAV em input\\")
        return []
    print(f"\n  Arquivos em input\\:\n")
    for i, f in enumerate(arquivos):
        print(f"  [{i+1}] {f.name}")
    print("=" * 55)
    return arquivos


def main():
    print("\n" + "=" * 55)
    print("  TRANSCREVER — PYTHONFAZ MEDIA")
    print(f"  Modelo Whisper: {WHISPER_MODEL}")
    print("=" * 55)

    validar_para_transcrever()

    arquivos = listar_arquivos()
    if not arquivos:
        return

    while True:
        op = input("  Escolha (número): ").strip()
        if op.isdigit() and 1 <= int(op) <= len(arquivos):
            arquivo = arquivos[int(op) - 1]
            break
        print("  ⚠️  Opção inválida.")

    transcrever(arquivo)
    os.startfile(str(DIR_OUTPUT))


if __name__ == "__main__":
    main()
