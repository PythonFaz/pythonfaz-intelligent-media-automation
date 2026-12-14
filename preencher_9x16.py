"""
=============================================================
  PREENCHER 9:16 — PYTHONFAZ MEDIA
=============================================================
Pega um MP4 que NÃO passou pelo pipeline (ex.: exportado do
Camtasia, editado à mão, etc.) e converte para 1080x1920
preenchendo a tela — sem tarja preta — usando o MESMO
filtro_recorte() já usado em legendas_shorts.py.

Não queima legendas, não mexe em áudio, não sobe pro YouTube.
Só resolve o "vídeo com barra preta". Se quiser legendas +
upload depois, rode o resultado pelo fluxo normal.

Input esperado em input\\:
    *.mp4   (qualquer resolução/proporção)

Output gerado em output\\:
    [nome]_vertical.mp4   ← já em 1080x1920, tela preenchida
=============================================================
"""

import subprocess
from pathlib import Path

from validador import DIR_INPUT, DIR_OUTPUT
from legendas_shorts import (
    VIDEO_W, VIDEO_H, MODO_RECORTE,
    obter_dimensoes, filtro_recorte,
)


def listar_mp4s() -> list[Path]:
    arquivos = sorted(
        [f for f in DIR_INPUT.iterdir() if f.is_file() and f.suffix.lower() == ".mp4"]
    )
    if not arquivos:
        print("  ⚠️  Nenhum MP4 em input\\")
        return []
    print("\n  Arquivos em input\\:\n")
    for i, f in enumerate(arquivos):
        print(f"  [{i+1}] {f.name}")
    print("=" * 55)
    return arquivos


def selecionar(arquivos: list[Path]) -> Path | None:
    while True:
        op = input("  Escolha (número, ou 'todos'): ").strip().lower()
        if op == "todos":
            return None  # sinal para processar tudo
        if op.isdigit() and 1 <= int(op) <= len(arquivos):
            return arquivos[int(op) - 1]
        print("  ⚠️  Opção inválida.")


def converter(arquivo: Path) -> bool:
    saida = DIR_OUTPUT / f"{arquivo.stem}_vertical.mp4"
    src_w, src_h = obter_dimensoes(str(arquivo))
    print(f"\n  🎬 {arquivo.name}")
    print(f"     {src_w}x{src_h} → {VIDEO_W}x{VIDEO_H}  (modo: {MODO_RECORTE})")

    filtro = filtro_recorte(src_w, src_h)
    flag = "-filter_complex" if MODO_RECORTE == "blur" else "-vf"

    res = subprocess.run([
        "ffmpeg", "-y", "-i", str(arquivo),
        flag, filtro,
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        str(saida),
    ], capture_output=True, text=True)

    if res.returncode != 0:
        print("  ❌ Erro ao converter:")
        print(res.stderr[-2000:])
        return False

    print(f"  ✅ Gerado: {saida.name}")
    return True


def main():
    print("\n" + "=" * 55)
    print("  PREENCHER 9:16 — corrige vídeo com tarja preta")
    print("=" * 55)

    arquivos = listar_mp4s()
    if not arquivos:
        return

    escolha = selecionar(arquivos)
    alvo = arquivos if escolha is None else [escolha]

    ok = 0
    for arquivo in alvo:
        if converter(arquivo):
            ok += 1

    print("\n" + "=" * 55)
    print(f"  ✅ PRONTO! {ok}/{len(alvo)} vídeo(s) convertido(s) em output\\")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
