r"""
=============================================================
  GERADOR DE VÍDEO — VÍDEO PROMOCIONAL — PYTHONFAZ MEDIA
=============================================================
Pega pares (imagem do promocional + mp3 do apresentador) da pasta input\,
gera um vídeo 9:16 com a IMAGEM ESTÁTICA durante toda a fala,
QUEIMA legenda karaokê por cima e sobe direto pro YouTube,
PRIVADO, sem playlist, sem revisão.

Reaproveita get_youtube / fazer_upload_padrao de modo_rapido.py
e transcrever / agrupar / gerar_ass de legendas_shorts.py
— não duplica a lógica de upload nem de legenda que já existe.

Input esperado em input\:
    <nome>.png ou <nome>.jpg   ← arte promocional (já pronta)
    <nome>.mp3                 ← narração (já pronta)

    O <nome> dos dois arquivos precisa ser IGUAL
    (ex: kim_kataguiri.png + kim_kataguiri.mp3)

Processa TODOS os pares encontrados em input\ de uma vez —
pensado pra rodar em lote quando você tiver vários conteúdos.

Output gerado em output\:
    <nome>_promocional.mp4    ← vídeo final 9:16, com legenda queimada
    <nome>.ass             ← legenda gerada (fica salva, caso queira revisar)
    <nome>_youtube.txt     ← metadados usados no upload
    Vídeo publicado no YouTube (privado, sem playlist)
=============================================================
"""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from validador import get_key, DIR_INPUT, DIR_OUTPUT, validar_para_promocional

import modo_rapido as MR       # reaproveita get_youtube / fazer_upload_padrao
import legendas_shorts as LS   # reaproveita transcrever / agrupar / gerar_ass (Whisper + ASS karaokê)

# =============================================================
#  CONFIG
# =============================================================

VIDEO_W = 1080
VIDEO_H = 1920

EXTENSOES_IMAGEM = (".png", ".jpg", ".jpeg")

# Se a imagem não vier exatamente 9:16, preenche as bordas com
# fundo desfocado da própria imagem (mesmo estilo já usado no
# resto do pipeline) em vez de barras pretas.
FILTRO_AJUSTE = (
    f"[0:v]scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,"
    f"crop={VIDEO_W}:{VIDEO_H},boxblur=30:8,eq=brightness=-0.15:saturation=0.6[bg];"
    f"[0:v]scale={VIDEO_W}:-2:force_original_aspect_ratio=decrease[fg];"
    f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
)

PROMPT_METADADOS = """\
Você é especialista em SEO para YouTube para conteúdo audiovisual.
O vídeo apresenta uma imagem de referência e uma narração sobre o conteúdo.

Com base no roteiro abaixo, gere:

1. TÍTULO: curto, direto, impactante. Máximo 60 caracteres. Sem aspas.
2. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta.
3. HASHTAGS: 8 hashtags relevantes. Use termos pertinentes ao conteúdo.
   Use apenas termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato, sem explicações:
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Roteiro:
{texto}
"""


# =============================================================
#  ENCONTRAR PARES imagem + mp3
# =============================================================

def encontrar_pares() -> list[tuple[Path, Path]]:
    """Retorna lista de (imagem, mp3) para todo par com o mesmo nome em input\\."""
    mp3s = sorted(DIR_INPUT.glob("*.mp3"))
    pares = []
    for mp3 in mp3s:
        imagem = None
        for ext in EXTENSOES_IMAGEM:
            candidata = DIR_INPUT / f"{mp3.stem}{ext}"
            if candidata.exists():
                imagem = candidata
                break
        if imagem:
            pares.append((imagem, mp3))
        else:
            print(f"  ⚠️  {mp3.name} não tem imagem correspondente ({mp3.stem}.png/.jpg) — pulando.")
    return pares


# =============================================================
#  VÍDEO — IMAGEM ESTÁTICA + ÁUDIO (etapa 1, ainda sem legenda)
# =============================================================

def gerar_video_estatico_temp(imagem: Path, audio: Path, saida_temp: str) -> bool:
    print(f"  🎬 [1/3] Montando imagem estática + áudio...")

    res = subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", str(imagem),
        "-i", str(audio),
        "-filter_complex", FILTRO_AJUSTE,
        "-c:v", "libx264", "-tune", "stillimage",
        "-c:a", "aac", "-b:a", "192k",
        "-pix_fmt", "yuv420p",
        "-shortest",
        "-preset", "fast", "-crf", "18",
        saida_temp
    ], capture_output=True, text=True)

    if res.returncode != 0:
        print("  ❌ Erro ao gerar vídeo:")
        print(res.stderr[-2000:])
        return False

    print("     ✅ Vídeo base gerado")
    return True


# =============================================================
#  LEGENDA — TRANSCREVE O MP3 E QUEIMA (karaokê, reaproveita legendas_shorts)
# =============================================================

def gerar_video_com_legenda(imagem: Path, audio: Path) -> Path | None:
    """
    Gera o vídeo estático (imagem + áudio), transcreve o áudio do apresentador
    com Whisper, monta o .ass karaokê (mesmo estilo dos Shorts normais)
    e queima por cima. Retorna o caminho do vídeo final.
    """
    nome_base = imagem.stem
    saida_final = DIR_OUTPUT / f"{nome_base}_promocional.mp4"
    video_temp = os.path.join(tempfile.gettempdir(), f"{nome_base}_promocional_temp.mp4")

    if not gerar_video_estatico_temp(imagem, audio, video_temp):
        return None

    print("  📝 [2/3] Transcrevendo narração (Whisper)...")
    palavras = LS.transcrever(str(audio))
    if not palavras:
        print("  ❌ Nenhuma palavra extraída — vídeo ficará sem legenda.")
        shutil.move(video_temp, saida_final)
        return saida_final

    grupos = LS.agrupar(palavras)
    ass_path = DIR_OUTPUT / f"{nome_base}.ass"
    ass_path.write_text(LS.gerar_ass(palavras, grupos), encoding="utf-8")
    print(f"     ✅ {len(grupos)} grupos de legenda — {ass_path.name} (salvo para revisão, se quiser)")

    print("  🔥 [3/3] Queimando legenda...")
    ass_temp = os.path.join(tempfile.gettempdir(), "media_promocional_legenda_temp.ass")
    shutil.copy(ass_path, ass_temp)
    ass_esc = ass_temp.replace("\\", "/").replace(":", "\\:")

    res = subprocess.run([
        "ffmpeg", "-y", "-i", video_temp,
        "-vf", f"ass='{ass_esc}'",
        "-c:v", "libx264", "-c:a", "copy",
        "-preset", "fast", "-crf", "18",
        str(saida_final)
    ], capture_output=True, text=True)

    for f in (video_temp, ass_temp):
        if os.path.exists(f):
            os.remove(f)

    if res.returncode != 0:
        print("  ❌ Erro ao queimar legenda:")
        print(res.stderr[-2000:])
        return None

    print(f"     ✅ Legenda queimada — {saida_final.name}")
    return saida_final


# =============================================================
#  METADADOS — A PARTIR DO ROTEIRO (SEM REVISÃO)
# =============================================================

def gerar_metadados_do_roteiro(nome_base: str) -> dict:
    """
    Procura um <nome>.txt em input\\ com o roteiro (o texto que o apresentador fala).
    Se não achar, usa o próprio nome do arquivo como base pro Gemini.
    """
    from google import genai

    roteiro_path = DIR_INPUT / f"{nome_base}.txt"
    if roteiro_path.exists():
        texto = roteiro_path.read_text(encoding="utf-8")
    else:
        print(f"  ℹ️  Nenhum {nome_base}.txt em input\\ — gerando metadados só com o nome do arquivo.")
        texto = nome_base.replace("_", " ")

    client = genai.Client(api_key=get_key("gemini", "api_key"))
    print("  🤖 Gerando metadados YouTube com Gemini (sem revisão)...")

    resposta = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=PROMPT_METADADOS.format(texto=texto),
    ).text.strip()

    meta = {"titulo": "", "resumo": "", "hashtags": ""}
    for linha in resposta.splitlines():
        if linha.startswith("TÍTULO:"):
            meta["titulo"] = linha.replace("TÍTULO:", "").strip()
        elif linha.startswith("RESUMO:"):
            meta["resumo"] = linha.replace("RESUMO:", "").strip()
        elif linha.startswith("HASHTAGS:"):
            meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()

    print(f"     ✅ Título: {meta['titulo']}")
    return meta


# =============================================================
#  MAIN — PROCESSA TODOS OS PARES, SEM PAUSAS
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  VÍDEO PROMOCIONAL — imagem estática + upload direto")
    print("=" * 55)

    validar_para_promocional()

    pares = encontrar_pares()
    if not pares:
        print(f"  ⚠️  Nenhum par imagem+mp3 encontrado em: {DIR_INPUT}")
        return

    print(f"  ✅ {len(pares)} conteúdo(s) encontrado(s) em input\\\n")

    for imagem, audio in pares:
        nome_base = imagem.stem
        print("\n" + "-" * 55)
        print(f"  ▶️  {nome_base}")
        print("-" * 55)

        mp4_final = gerar_video_com_legenda(imagem, audio)
        if not mp4_final:
            continue

        meta = gerar_metadados_do_roteiro(nome_base)
        MR.fazer_upload_padrao(mp4_final, meta)

    print("\n" + "=" * 55)
    print("  ✅ LOTE CONCLUÍDO")
    print("  🔒 Vídeos publicados como PRIVADO — revise e publique")
    print("     quando quiser no YouTube Studio.")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
