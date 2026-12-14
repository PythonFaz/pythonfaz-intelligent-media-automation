'\n=============================================================\n  SHORTS COM THUMB — PYTHONFAZ MEDIA\n=============================================================\nPega UMA narração (.mp3 ou .mp4 — do mp4 só o áudio é usado) e as\nimagens (1.png, 2.png, 3.png... ou\nthumb.png) da pasta input\\, gera a legenda karaokê no mesmo\npadrão do resto do canal, usa essas imagens como fundo do vídeo\nem sequência (slideshow) — cada uma AMPLIADA/CORTADA para\npreencher a tela 9:16 inteira (sem tarja de blur em cima/embaixo,\nsem sobra preta) — queima a legenda por cima e sobe direto pro\ncanal, sem nenhuma pausa para revisão.\n\nO tempo do áudio é dividido igualmente entre as imagens\nencontradas (3 imagens = 3 blocos iguais, cobrindo a narração\ninteira em sequência).\n\nPara preencher a tela SEM cortar nada de importante, gere as\nimagens já em formato 9:16 (1080x1920) — nesse caso o\nampliar/cortar vira só um ajuste fino. Se vier em outra\nproporção (paisagem, por exemplo), o corte automático ainda\npreenche a tela inteira, só que cortando mais das bordas.\n\nO título usado no upload é lido diretamente do texto que está\nescrito na primeira imagem encontrada (via Gemini, com visão),\ne as hashtags são sugeridas pelo Gemini no mesmo padrão de SEO\njá usado no canal.\n\nÚnico ponto de interação: uma pergunta de sim/não perguntando se usa\nas imagens encontradas como fundo (Enter = sim). Fora isso, roda do\ninício ao fim sozinho. (Se houver mais de um MP3/MP4 em input\\, usa\no primeiro por ordem alfabética e avisa no log — não pergunta nada.)\n\nDefaults deste fluxo:\n    • Áudio       → único *.mp3 ou *.mp4 em input\\ (ou o primeiro, se houver\n                    vários; se for mp4, só o áudio é usado — o fundo do vídeo\n                    continua vindo das imagens, não do vídeo do mp4)\n    • Imagens     → 1.png, 2.png, 3.png... (até 20) em input\\, cada uma\n                    redimensionada para cobrir 1080x1920 e preencher a\n                    tela inteira. Se nenhuma numerada existir, cai para\n                    um único input\thumb.png (comportamento antigo).\n    • Legenda     → gerada direto pelo Whisper, sem abrir p/ revisão\n    • Título      → extraído literalmente do texto da 1ª imagem (Gemini)\n    • Hashtags    → sugeridas pelo Gemini, sem revisão\n    • Playlist    → nenhuma\n    • Privacidade → PRIVADO (revise e publique no YouTube Studio)\n    • Categoria / "feito para crianças" → mesmos defaults de modo_rapido.py\n      (categoria "25 - Educação", não feito para crianças).\n\nInput esperado em input\\:\n    [algum_nome].mp3/.mp4   ← narração já pronta (você revisa antes de rodar;\n                              se for mp4, só o áudio é usado)\n    1.png, 2.png, 3.png...  ← imagens que viram o fundo, em sequência\n    (ou thumb.png, se preferir usar só uma imagem)\n\nOutput gerado em output\\:\n    [nome]_short.mp4    ← vídeo 9:16, imagens preenchendo a tela, legenda queimada\n    [nome].ass          ← legendas geradas\n    [nome]_youtube.txt  ← metadados usados no upload\n    Vídeo publicado no YouTube (privado, sem playlist)\n\nReaproveita a lógica já existente em legendas_shorts.py (transcrição,\ngeração do .ass, queima de legenda) e em modo_rapido.py (upload sem\nrevisão, privado, sem playlist) — não duplica nada disso aqui.\n=============================================================\n'

import os
import subprocess
import tempfile
from pathlib import Path

from validador import validar_para_shorts_thumb, DIR_INPUT, DIR_OUTPUT, get_key

import legendas_shorts as LS
import modo_rapido as MR

NOME_THUMB = "thumb.png"
MAX_IMAGENS_NUMERADAS = 20

PROMPT_METADADOS_THUMB = """\
Você é especialista em SEO para YouTube para conteúdo audiovisual.

Primeiro, leia com atenção o texto/manchete escrito na imagem anexada
(o título em destaque, geralmente em letras grandes). Transcreva esse
texto literalmente — sem parafrasear, sem resumir — corrigindo apenas
acentuação óbvia se estiver faltando.

Depois, com base na transcrição do áudio abaixo, gere:

1. TÍTULO: exatamente o texto que está escrito na imagem. Máximo 100 caracteres.
2. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta.
3. HASHTAGS: 8 hashtags relevantes. Use termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato, sem explicações:
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Transcrição do áudio:
{transcricao}
"""


# =============================================================
#  SELEÇÃO DE ARQUIVOS (sem perguntar nada)
# =============================================================

def escolher_audio() -> Path | None:
    'Pega o único arquivo de narração em input\\ — aceita .mp3 ou .mp4\n    (do mp4 só o áudio é usado; o fundo continua vindo das imagens).'
    candidatos = sorted(
        f for f in DIR_INPUT.iterdir()
        if f.is_file() and f.suffix.lower() in (".mp3", ".mp4")
    )
    if not candidatos:
        return None
    if len(candidatos) > 1:
        print(f"  ⚠️  Vários MP3/MP4 em input\\, usando: {candidatos[0].name}")
    return candidatos[0]


def obter_thumb() -> Path | None:
    """Procura thumb.png, thumb.jpg ou thumb.jpeg em input\\ (nessa ordem)."""
    base = Path(NOME_THUMB).stem  # "thumb"
    for ext in ("png", "jpg", "jpeg"):
        p = DIR_INPUT / f"{base}.{ext}"
        if p.exists():
            return p
    return None


def encontrar_imagens_slideshow() -> list[Path]:
    '\n    Procura 1.png, 2.png, 3.png ... (até MAX_IMAGENS_NUMERADAS) em input\\.\n    Se não achar nenhuma numerada, cai para um único thumb.png (modo antigo).\n    '
    imagens = []
    for i in range(1, MAX_IMAGENS_NUMERADAS + 1):
        achou = False
        for ext in ("png", "jpg", "jpeg"):
            p = DIR_INPUT / f"{i}.{ext}"
            if p.exists():
                imagens.append(p)
                achou = True
                break
        if not achou:
            break  # sequência parou (ex: achou 1.png e 2.png, mas não 3.png)

    if imagens:
        return imagens

    thumb = obter_thumb()
    return [thumb] if thumb else []


# =============================================================
#  FUNDO 9:16 — IMAGENS PREENCHENDO A TELA INTEIRA (SLIDESHOW)
# =============================================================

def gerar_fundo_imagens_cobrindo_tela(imagens: list[Path], audio_path: Path, saida: str):
    """
    Usa as imagens como fundo do short em sequência, AMPLIANDO e
    CORTANDO o excesso de cada uma para cobrir 1080x1920 de ponta a
    ponta (sem blur, sem sobra preta). O tempo do áudio é dividido
    igualmente entre elas. Diferente do imagem_para_9x16_temp() usado
    no slideshow antigo, que encaixa a imagem inteira e sobra fundo em
    blur (deixa pequena "no meio da tela").
    """
    w, h = LS.VIDEO_W, LS.VIDEO_H
    duracao_total = LS.obter_duracao_audio(str(audio_path))
    dur_cada = duracao_total / len(imagens)
    filtro_cover = f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1,fps=30"

    cmd = ["ffmpeg", "-y"]
    for img in imagens:
        cmd += ["-loop", "1", "-t", f"{dur_cada:.3f}", "-i", str(img)]
    cmd += ["-i", str(audio_path)]
    idx_audio = len(imagens)

    filtro_partes = [f"[{i}:v]{filtro_cover}[v{i}]" for i in range(len(imagens))]
    concat_in = "".join(f"[v{i}]" for i in range(len(imagens)))
    filtro_partes.append(f"{concat_in}concat=n={len(imagens)}:v=1:a=0[vout]")

    print(f"  🖼️  Ampliando {len(imagens)} imagem(ns) para preencher a tela 9:16 ({dur_cada:.1f}s cada)...")
    subprocess.run([
        *cmd,
        "-filter_complex", ";".join(filtro_partes),
        "-map", "[vout]", "-map", f"{idx_audio}:a",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        saida,
    ], capture_output=True, check=True)


# =============================================================
#  METADADOS — TÍTULO LIDO DA IMAGEM + HASHTAGS SUGERIDAS
# =============================================================

def gerar_metadados_com_imagem(ass_path: str, imagem_titulo: Path, nome_base: str) -> dict:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=get_key("gemini", "api_key"))
    transcricao = LS.extrair_texto_ass(ass_path)
    imagem_bytes = imagem_titulo.read_bytes()
    mime = "image/jpeg" if imagem_titulo.suffix.lower() in (".jpg", ".jpeg") else "image/png"

    print("  🤖 Lendo título da imagem e gerando hashtags com Gemini (sem revisão)...")
    resposta = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Part.from_bytes(data=imagem_bytes, mime_type=mime),
            PROMPT_METADADOS_THUMB.format(transcricao=transcricao),
        ],
    ).text.strip()

    meta = {"titulo": "", "resumo": "", "hashtags": ""}
    for linha in resposta.splitlines():
        if linha.startswith("TÍTULO:"):
            meta["titulo"] = linha.replace("TÍTULO:", "").strip()
        elif linha.startswith("RESUMO:"):
            meta["resumo"] = linha.replace("RESUMO:", "").strip()
        elif linha.startswith("HASHTAGS:"):
            meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()

    conteudo = "\n".join([
        "=" * 55, "  METADADOS PARA O YOUTUBE (título lido da imagem — sem revisão)", "=" * 55, "",
        f"📌 TÍTULO (extraído de {imagem_titulo.name}):", f"   {meta['titulo']}", "",
        "📄 DESCRIÇÃO:", f"   {meta['resumo']}", "", MR.RODAPE, "",
        "🏷️  HASHTAGS:", f"   {meta['hashtags']}", "", "=" * 55,
    ])
    caminho = DIR_OUTPUT / f"{nome_base}_youtube.txt"
    caminho.write_text(conteudo, encoding="utf-8")
    print(f"  ✅ Título: {meta['titulo']}")
    return meta


# =============================================================
#  PIPELINE PRINCIPAL
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  SHORTS COM THUMB — legenda + fundo + upload, sem pausas")
    print("=" * 55)

    validar_para_shorts_thumb()

    audio = escolher_audio()
    if not audio:
        print("  ⚠️  Nenhum MP3/MP4 em input\\")
        return

    imagens = encontrar_imagens_slideshow()
    usar_imagens = False
    if imagens:
        print(f"\n  ✅ Imagens encontradas ({len(imagens)}): {', '.join(i.name for i in imagens)}")
        resposta = input("  ❓ Usar essas imagens como fundo do short? [S/n]: ").strip().lower()
        usar_imagens = resposta in ("", "s", "sim")

    print(f"\n  ✅ Áudio: {audio.name}")
    if usar_imagens:
        print(f"  ✅ Fundo: imagens ({len(imagens)})")
    else:
        print("  ✅ Fundo: padrão (sem imagens)")
    print("  ▶️  A partir daqui roda sem mais perguntas...\n")

    # 1) Transcreve e gera o .ass (mesmo padrão karaokê do canal, sem revisão)
    ass_path = LS.pipeline_gerar_ass(audio)
    if not ass_path:
        print("  ❌ Falha ao gerar legendas.")
        return

    # 2) Fundo 9:16 — imagens preenchendo a tela em sequência (se confirmado),
    #    ou o padrão do próprio pipeline_queimar (sem imagens)
    if usar_imagens:
        tmp_fundo = os.path.join(tempfile.gettempdir(), f"{audio.stem}_thumb_fundo.mp4")
        try:
            gerar_fundo_imagens_cobrindo_tela(imagens, audio, tmp_fundo)
        except subprocess.CalledProcessError as e:
            print("  ❌ Erro ao montar o fundo com as imagens:")
            print((e.stderr or b"").decode(errors="ignore")[-2000:])
            return

        # 3) Queima a legenda em cima do fundo (reaproveita legendas_shorts.py)
        LS.pipeline_queimar(audio, ass_path, temp_externo=tmp_fundo)
        if os.path.exists(tmp_fundo):
            os.remove(tmp_fundo)
    else:
        # 3) Queima a legenda usando o comportamento padrão do pipeline (sem imagens)
        LS.pipeline_queimar(audio, ass_path)

    mp4_final = DIR_OUTPUT / f"{audio.stem}_short.mp4"
    if not mp4_final.exists():
        print("  ❌ Falha ao gerar o vídeo final.")
        return

    # 4) Título lido da 1ª imagem + hashtags sugeridas, sem revisão
    meta = gerar_metadados_com_imagem(ass_path, imagens[0], audio.stem)

    # 5) Upload direto — PRIVADO, sem playlist (mesmos defaults do modo_rapido.py)
    MR.fazer_upload_padrao(mp4_final, meta)

    print("\n" + "=" * 55)
    print("  ✅ PRONTO!")
    print("  🔒 Vídeo publicado como PRIVADO — revise e publique")
    print("     quando quiser no YouTube Studio.")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
