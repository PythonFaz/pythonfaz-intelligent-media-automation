'\n=============================================================\n  COMPRIMIR VIDEO — PYTHONFAZ MEDIA\n=============================================================\nComprime MP4 da pasta input\\ para envio por WhatsApp.\n\nEstratégia:\n  - Reduz resolução para 720p (ou menos se necessário)\n  - CRF alto para menor tamanho possível\n  - Audio reduzido para mono 64k\n  - Alvo: menor arquivo possível mantendo assistível\n\nInput esperado em input\\:\n    *.mp4\n\nOutput gerado em output\\:\n    [nome]_whatsapp.mp4\n\nRequisitos:\n    FFmpeg instalado e no PATH\n=============================================================\n'

import os
import subprocess
from pathlib import Path

from validador import (
    validar_ffmpeg, validar_pasta_input, validar_pasta_output,
    DIR_INPUT, DIR_OUTPUT,
)

# =============================================================
#  CONFIG
# =============================================================

# Resoluções tentadas em ordem — para no primeiro que atingir o alvo
RESOLUCOES = [720, 480, 360]

# CRF por resolução — quanto maior, menor o arquivo (max 51)
CRF_POR_RES = {720: 32, 480: 35, 360: 38}

# Tamanho alvo em MB
TAMANHO_ALVO_MB = 16   # limite seguro para WhatsApp sem compressão extra

# Audio
AUDIO_BITRATE  = "64k"
AUDIO_CANAIS   = 1       # mono

# =============================================================
#  FUNÇÕES
# =============================================================

def tamanho_mb(path: str) -> float:
    return Path(path).stat().st_size / (1024 * 1024)


def obter_info(path: str) -> tuple[int, int, float]:
    """Retorna (largura, altura, duracao_segundos)."""
    import json
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-show_entries", "format=duration",
        "-of", "json", path
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    dados = json.loads(r.stdout)
    w = dados["streams"][0]["width"]
    h = dados["streams"][0]["height"]
    dur = float(dados["format"]["duration"])
    return w, h, dur


def comprimir(origem: str, destino: str, altura: int, crf: int) -> bool:
    """Comprime o vídeo para a altura alvo com o CRF dado."""
    res = subprocess.run([
        "ffmpeg", "-y", "-i", origem,
        "-vf", f"scale=-2:{altura}",
        "-c:v", "libx264",
        "-crf", str(crf),
        "-preset", "slow",       # slow = melhor compressão pelo mesmo CRF
        "-c:a", "aac",
        "-b:a", AUDIO_BITRATE,
        "-ac", str(AUDIO_CANAIS),
        "-movflags", "+faststart", # otimiza para streaming/envio
        destino
    ], capture_output=True, text=True)
    return res.returncode == 0


def comprimir_video(arquivo: Path):
    print(f"\n  {'='*50}")
    print(f"  📹 {arquivo.name}")
    print(f"  {'='*50}")

    w, h, dur = obter_info(str(arquivo))
    tam_orig = tamanho_mb(str(arquivo))

    print(f"  Original : {w}x{h}  |  {dur:.0f}s  |  {tam_orig:.1f} MB")

    destino = str(DIR_OUTPUT / f"{arquivo.stem}_whatsapp.mp4")
    sucesso = False

    for altura in RESOLUCOES:
        # Pula se a resolução alvo for maior que o original
        if altura >= h:
            altura = h

        crf = CRF_POR_RES.get(altura, 38)
        print(f"  ⚙️  Tentando {altura}p / CRF {crf}...", end=" ", flush=True)

        ok = comprimir(str(arquivo), destino, altura, crf)
        if not ok:
            print("erro no FFmpeg")
            continue

        tam_novo = tamanho_mb(destino)
        reducao  = (1 - tam_novo / tam_orig) * 100
        print(f"{tam_novo:.1f} MB  ({reducao:.0f}% menor)")

        sucesso = True

        if tam_novo <= TAMANHO_ALVO_MB:
            print(f"  ✅ Dentro do alvo ({TAMANHO_ALVO_MB} MB)")
            break
        elif altura == RESOLUCOES[-1]:
            print(f"  ⚠️  Abaixo do alvo mas é o menor possível")
        else:
            print(f"  ↘️  Ainda acima de {TAMANHO_ALVO_MB} MB — tentando resolução menor...")

    if sucesso:
        tam_final = tamanho_mb(destino)
        print(f"\n  ✅ Salvo: {Path(destino).name}")
        print(f"  📦 {tam_orig:.1f} MB → {tam_final:.1f} MB")
    else:
        print("  ❌ Falha na compressão.")


# =============================================================
#  MENU
# =============================================================

def listar_mp4s() -> list[Path]:
    arquivos = sorted([f for f in DIR_INPUT.iterdir()
                       if f.is_file() and f.suffix.lower() == ".mp4"])
    if not arquivos:
        print("  ⚠️  Nenhum MP4 em input\\")
        return []

    print(f"\n  Arquivos em input\\:\n")
    for i, f in enumerate(arquivos):
        tam = tamanho_mb(str(f))
        print(f"  [{i+1}] {f.name}  ({tam:.1f} MB)")
    print("=" * 55)
    return arquivos


def main():
    print("\n" + "=" * 55)
    print("  COMPRIMIR VÍDEO — WHATSAPP")
    print(f"  Alvo: menor que {TAMANHO_ALVO_MB} MB")
    print("=" * 55)

    validar_ffmpeg()
    validar_pasta_input(["mp4"])
    validar_pasta_output()

    arquivos = listar_mp4s()
    if not arquivos:
        return

    print(f"  [0] Comprimir TODOS")
    print("=" * 55)

    while True:
        op = input("  Escolha (número): ").strip()
        if op == "0":
            for f in arquivos:
                comprimir_video(f)
            break
        elif op.isdigit() and 1 <= int(op) <= len(arquivos):
            comprimir_video(arquivos[int(op) - 1])
            break
        else:
            print("  ⚠️  Opção inválida.")

    os.startfile(str(DIR_OUTPUT))
    print("\n" + "=" * 55)
    print("  ✅ Pronto!")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
