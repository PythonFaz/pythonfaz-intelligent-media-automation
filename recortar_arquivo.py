'\n=============================================================\n  RECORTAR ARQUIVO - PYTHONFAZ MEDIA\n=============================================================\nRecorta um trecho de um MP4 que JA ESTA em input\\ (sem baixar\nnada do YouTube). Pergunta inicio e fim no terminal, valida\ntudo (arquivo, formato, duracao) e só entao roda o ffmpeg.\n\nInput esperado em input\\:\n    um unico arquivo .mp4\n\nOutput gerado em output\\:\n    [nome]_trecho.mp4\n\nRequisitos:\n    FFmpeg (e ffprobe) instalado e no PATH\n=============================================================\n'

import os
import subprocess
from pathlib import Path

from validador import validar_ffmpeg, validar_pasta_output, DIR_INPUT, DIR_OUTPUT

# =============================================================
#  HELPERS
# =============================================================

def encontrar_mp4() -> Path:
    arquivos = list(DIR_INPUT.glob("*.mp4"))
    if not arquivos:
        print("\n  Erro: nenhum arquivo .mp4 encontrado em input\\.")
        raise SystemExit(1)
    if len(arquivos) > 1:
        print(f"\n  Erro: {len(arquivos)} arquivos .mp4 encontrados em input\\.")
        print("  Deixe apenas 1 video na pasta.")
        for a in arquivos:
            print(f"    - {a.name}")
        raise SystemExit(1)
    return arquivos[0]


def tempo_para_segundos(t: str) -> float:
    partes = t.strip().split(":")
    if len(partes) == 2:
        return int(partes[0]) * 60 + float(partes[1])
    elif len(partes) == 3:
        return int(partes[0]) * 3600 + int(partes[1]) * 60 + float(partes[2])
    return float(t)


def fmt_tempo(s: float) -> str:
    h = int(s // 3600); m = int((s % 3600) // 60); sc = int(s % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{sc:02d}"
    return f"{m:02d}:{sc:02d}"


def obter_duracao(mp4_path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrapper=1:nokey=1", str(mp4_path)],
        capture_output=True, text=True
    )
    try:
        return float(res.stdout.strip())
    except ValueError:
        return 0.0


def perguntar_tempo(label: str, obrigatorio: bool = True) -> str | None:
    while True:
        sufixo = "" if obrigatorio else " (Enter = ate o final)"
        valor = input(f"  {label} (MM:SS ou HH:MM:SS){sufixo}: ").strip()
        if not valor and not obrigatorio:
            return None
        try:
            tempo_para_segundos(valor)
            return valor
        except ValueError:
            print("  Formato invalido. Exemplo: 02:30 ou 01:02:30")


def validar_intervalo(mp4_path: Path, inicio: str, fim: str | None) -> float:
    duracao = obter_duracao(mp4_path)
    ini_s = tempo_para_segundos(inicio)

    if duracao and ini_s >= duracao:
        print(f"\n  Erro: inicio ({inicio}) e maior que a duracao do video ({fmt_tempo(duracao)}).")
        raise SystemExit(1)

    if fim:
        fim_s = tempo_para_segundos(fim)
        if fim_s <= ini_s:
            print(f"\n  Erro: fim ({fim}) precisa ser maior que inicio ({inicio}).")
            raise SystemExit(1)
        if duracao and fim_s > duracao:
            print(f"\n  Erro: fim ({fim}) e maior que a duracao do video ({fmt_tempo(duracao)}).")
            raise SystemExit(1)
        return fim_s - ini_s

    return (duracao - ini_s) if duracao else 0.0

# =============================================================
#  RECORTE
# =============================================================

def recortar(mp4_path: Path, inicio: str, fim: str | None) -> Path:
    nome_base = mp4_path.stem
    saida = DIR_OUTPUT / f"{nome_base}_trecho.mp4"

    comando = [
        "ffmpeg", "-y",
        "-ss", str(tempo_para_segundos(inicio)),
        "-i", str(mp4_path),
    ]
    if fim:
        dur = tempo_para_segundos(fim) - tempo_para_segundos(inicio)
        comando += ["-t", str(dur)]

    comando += [
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        str(saida)
    ]

    print(f"\n  Recortando {inicio} -> {fim if fim else 'final do video'}...")
    res = subprocess.run(comando, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"\n  Erro no FFmpeg:\n{res.stderr[-1000:]}")
        raise SystemExit(1)

    print(f"  Salvo: {saida.name}")
    return saida

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  RECORTAR ARQUIVO - PYTHONFAZ MEDIA")
    print("=" * 55)

    print("\n  Validando ambiente...\n")
    validar_ffmpeg()
    validar_pasta_output()

    mp4_path = encontrar_mp4()
    print(f"  Video encontrado: {mp4_path.name}")

    duracao = obter_duracao(mp4_path)
    if duracao:
        print(f"  Duracao total: {fmt_tempo(duracao)}")

    print()
    inicio = perguntar_tempo("Inicio", obrigatorio=True)
    fim = perguntar_tempo("Fim", obrigatorio=False)

    dur_trecho = validar_intervalo(mp4_path, inicio, fim)

    print(f"\n  Resumo:")
    print(f"    Video : {mp4_path.name}")
    print(f"    Trecho: {inicio} -> {fim if fim else 'final do video'}")
    if dur_trecho:
        print(f"    Duracao do recorte: {fmt_tempo(dur_trecho)}")

    confirma = input("\n  Confirmar recorte? (Enter = sim / N = cancelar): ").strip().upper()
    if confirma == "N":
        print("  Cancelado.")
        return

    saida = recortar(mp4_path, inicio, fim)
    os.startfile(str(DIR_OUTPUT))

    print("\n" + "=" * 55)
    print("  Pronto!")
    print(f"  {saida.name}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
