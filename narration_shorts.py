"""
=============================================================
  GERADOR DE SHORTS 9:16 COM LEGENDAS KARAOKÊ — APRESENTADOR
=============================================================
Menu interativo com dois modos:

  [1] Gerar .ass  → transcreve com Whisper e abre no VSCode
  [2] Queimar     → converte para 9:16 e queima o .ass revisado
  [3] Tudo de uma vez (sem pausa para revisão)

Requisitos:
    pip install openai-whisper
    FFmpeg instalado e no PATH
=============================================================
"""

import os
import re
import subprocess
import tempfile
import shutil
from pathlib import Path

import whisper
import google.generativeai as genai

# =============================================================
#  CONFIG
# =============================================================

PASTA_ENTRADA = str(Path(__file__).resolve().parent / "input")
PASTA_SAIDA   = str(Path(__file__).resolve().parent / "output")

VIDEO_W = 1080
VIDEO_H = 1920

WHISPER_MODEL = "small"

# Modo de recorte para 9:16:
#   "blur"  → fundo desfocado (recomendado para Shorts)
#   "crop"  → recorta o centro
#   "pad"   → barras pretas
MODO_RECORTE = "blur"

# Gemini — usado para gerar título, resumo e hashtags
from validador import get_key

# Rodapé fixo adicionado à descrição
RODAPE_DESCRICAO = """\
✅ INSCREVA-SE NO CANAL:


"""

# =============================================================
#  ESTILO DAS LEGENDAS
# =============================================================

PALAVRAS_POR_GRUPO = 3

FONT_PATH = str(Path(__file__).resolve().parent / "fonts" / "Montserrat-Bold.ttf")

FONT_SIZE       = 85    # Proporcional ao rosto do apresentador
LEGENDA_Y_RATIO = 0.78  # Zona segura: abaixo do rosto, acima da barra do YouTube

COR_PALAVRA_ATIVA  = "&H00FFFF&"    # Amarelo
COR_PALAVRA_NORMAL = "&HFFFFFF&"    # Branco
COR_CONTORNO       = "&H00000000&"  # Preto sólido
COR_SOMBRA         = "&HC0000000&"  # Sombra opaca
CONTORNO           = 4              # Borda grossa para legibilidade


# =============================================================
#  FUNÇÕES — TRANSCRIÇÃO E LEGENDAS
# =============================================================

def transcrever_com_timestamps(video_path: str) -> list[dict]:
    print(f"  🔍 Transcrevendo: {Path(video_path).name}")

    audio_temp = os.path.join(tempfile.gettempdir(), "apresentador_audio_temp.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-acodec", "pcm_s16le", audio_temp
    ], capture_output=True)

    model = whisper.load_model(WHISPER_MODEL)
    resultado = model.transcribe(audio_temp, language="pt", word_timestamps=True)

    if os.path.exists(audio_temp):
        os.remove(audio_temp)

    palavras = []
    for seg in resultado["segments"]:
        if "words" in seg:
            for w in seg["words"]:
                palavras.append({
                    "word":  w["word"].strip(),
                    "start": w["start"],
                    "end":   w["end"],
                })

    print(f"     ✅ {len(palavras)} palavras extraídas")
    return palavras


def agrupar_palavras(palavras: list[dict], n: int) -> list[dict]:
    grupos = []
    for i in range(0, len(palavras), n):
        bloco = palavras[i:i+n]
        grupos.append({
            "words": bloco,
            "start": bloco[0]["start"],
            "end":   bloco[-1]["end"],
        })
    return grupos


def formatar_tempo_ass(segundos: float) -> str:
    h  = int(segundos // 3600)
    m  = int((segundos % 3600) // 60)
    s  = int(segundos % 60)
    cs = int((segundos % 1) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def gerar_ass(palavras: list[dict], grupos: list[dict]) -> str:
    nome_fonte = Path(FONT_PATH).stem
    y_pos = int(VIDEO_H * LEGENDA_Y_RATIO)

    cabecalho = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {VIDEO_W}
PlayResY: {VIDEO_H}
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,{nome_fonte},{FONT_SIZE},{COR_PALAVRA_NORMAL},&H000000FF&,{COR_CONTORNO},{COR_SOMBRA},-1,0,0,0,100,100,0,0,1,{CONTORNO},2,2,20,20,{y_pos},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""

    linhas = []
    for grupo in grupos:
        for idx_ativa, palavra_ativa in enumerate(grupo["words"]):
            t_start = formatar_tempo_ass(palavra_ativa["start"])
            t_end   = formatar_tempo_ass(palavra_ativa["end"])

            partes = []
            for idx, w in enumerate(grupo["words"]):
                if idx == idx_ativa:
                    partes.append(
                        f"{{\\c{COR_PALAVRA_ATIVA}\\b1}}{w['word']}{{\\c{COR_PALAVRA_NORMAL}\\b0}}"
                    )
                else:
                    partes.append(w["word"])

            texto = " ".join(partes)
            linhas.append(
                f"Dialogue: 0,{t_start},{t_end},Default,,0,0,0,,{texto}"
            )

    return cabecalho + "\n".join(linhas)


# =============================================================
#  FUNÇÕES — RECORTE 9:16
# =============================================================

def obter_dimensoes_video(video_path: str) -> tuple[int, int]:
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height",
        "-of", "csv=p=0",
        video_path
    ]
    resultado = subprocess.run(cmd, capture_output=True, text=True)
    w, h = resultado.stdout.strip().split(",")
    return int(w), int(h)


def montar_filtro_recorte(src_w: int, src_h: int) -> str:
    proporcao_src  = src_w / src_h
    proporcao_dest = VIDEO_W / VIDEO_H

    if MODO_RECORTE == "crop":
        if proporcao_src > proporcao_dest:
            return f"scale=-2:{VIDEO_H},crop={VIDEO_W}:{VIDEO_H}"
        else:
            return f"scale={VIDEO_W}:-2,crop={VIDEO_W}:{VIDEO_H}"

    elif MODO_RECORTE == "pad":
        return (
            f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=decrease,"
            f"pad={VIDEO_W}:{VIDEO_H}:(ow-iw)/2:(oh-ih)/2:black"
        )

    else:  # blur
        fundo = (
            f"[0:v]scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,"
            f"crop={VIDEO_W}:{VIDEO_H},"
            f"boxblur=30:8,"
            f"eq=brightness=-0.15:saturation=0.6[bg]"
        )
        if proporcao_src > proporcao_dest:
            frente = f"[0:v]scale={VIDEO_W}:-2[fg]"
        else:
            frente = f"[0:v]scale=-2:{VIDEO_H}[fg]"
        return f"{fundo};{frente};[bg][fg]overlay=(W-w)/2:(H-h)/2"


# =============================================================
#  PIPELINES
# =============================================================

def pipeline_gerar_ass(video_path: str) -> str | None:
    """Transcreve e salva o .ass. Retorna o caminho do .ass gerado."""
    nome = Path(video_path).stem
    pasta_saida = Path(PASTA_SAIDA)
    pasta_saida.mkdir(parents=True, exist_ok=True)
    ass_path = str(pasta_saida / f"{nome}.ass")

    palavras = transcrever_com_timestamps(video_path)
    if not palavras:
        print("  ❌ Nenhuma palavra extraída. Verifique o áudio.")
        return None

    grupos = agrupar_palavras(palavras, PALAVRAS_POR_GRUPO)
    Path(ass_path).write_text(gerar_ass(palavras, grupos), encoding="utf-8")
    print(f"     ✅ {len(grupos)} grupos — .ass salvo em: {ass_path}")
    return ass_path


def pipeline_queimar(video_path: str, ass_path: str):
    """Converte para 9:16 e queima o .ass no vídeo."""
    nome = Path(video_path).stem
    pasta_saida = Path(PASTA_SAIDA)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    temp_9x16   = os.path.join(tempfile.gettempdir(), f"{nome}_9x16_temp.mp4")
    output_path = str(pasta_saida / f"{nome}_short.mp4")

    # Etapa 1: converter para 9:16
    print(f"  [1/2] Convertendo para 9:16 (modo: {MODO_RECORTE})...")
    src_w, src_h = obter_dimensoes_video(video_path)
    print(f"        {src_w}x{src_h} → {VIDEO_W}x{VIDEO_H}")

    filtro = montar_filtro_recorte(src_w, src_h)
    flag_filtro = "-filter_complex" if MODO_RECORTE == "blur" else "-vf"

    res = subprocess.run([
        "ffmpeg", "-y", "-i", video_path,
        flag_filtro, filtro,
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        temp_9x16
    ], capture_output=True, text=True)

    if res.returncode != 0:
        print("  ❌ Erro ao converter para 9:16:")
        print(res.stderr[-2000:])
        return
    print("     ✅ 9:16 gerado")

    # Etapa 2: queimar legendas
    print(f"  [2/2] Queimando legendas...")
    ass_temp = os.path.join(tempfile.gettempdir(), "apresentador_legendas_temp.ass")
    shutil.copy(ass_path, ass_temp)
    ass_escaped = ass_temp.replace("\\", "/").replace(":", "\\:")

    res = subprocess.run([
        "ffmpeg", "-y",
        "-i", temp_9x16,
        "-vf", f"ass='{ass_escaped}'",
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        output_path
    ], capture_output=True, text=True)

    for f in [temp_9x16, ass_temp]:
        if os.path.exists(f):
            os.remove(f)

    if res.returncode != 0:
        print("  ❌ Erro ao queimar legendas:")
        print(res.stderr[-2000:])
        return

    print(f"     ✅ Short salvo: {Path(output_path).name}")
    print(f"\n  🎉 Pronto! → {output_path}\n")


# =============================================================
#  FUNÇÕES — UTILITÁRIOS
# =============================================================

def extrair_texto_do_ass(ass_path: str) -> str:
    """Extrai o texto limpo de um .ass (sem tags de formatação)."""
    linhas = Path(ass_path).read_text(encoding="utf-8").splitlines()
    palavras_vistas = set()
    palavras = []
    for linha in linhas:
        if not linha.startswith("Dialogue:"):
            continue
        # Pega o texto após a 9ª vírgula
        partes = linha.split(",", 9)
        if len(partes) < 10:
            continue
        texto = partes[9]
        # Remove tags ASS: {\...}
        texto = re.sub(r"\{[^}]*\}", "", texto).strip()
        for palavra in texto.split():
            if palavra not in palavras_vistas:
                palavras_vistas.add(palavra)
                palavras.append(palavra)
    return " ".join(palavras)


# =============================================================
#  FUNÇÕES — GEMINI (título, resumo, hashtags)
# =============================================================

def get_gemini():
    genai.configure(api_key=get_key("gemini", "api_key"))
    return genai.GenerativeModel("gemini-2.5-flash")


def gerar_metadados_youtube(transcricao: str) -> dict:
    """
    Recebe a transcrição do vídeo e retorna via Gemini:
      - titulo: sugestão de título para o Short
      - resumo: descrição curta para o YouTube (3-4 linhas)
      - hashtags: lista de hashtags contextuais
    """
    print("  🤖 Gerando metadados com Gemini...")

    model = get_gemini()
    prompt = f"""
Você é especialista em SEO para YouTube para conteúdo audiovisual.
Com base na transcrição abaixo de um Short, gere:

1. TÍTULO: curto, direto, impactante. Máximo 60 caracteres. Sem aspas.
2. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta. Sem hashtags aqui.
3. HASHTAGS: 8 hashtags relevantes ao contexto do vídeo. Use termos pertinentes ao conteúdo. O restante deve ser contextual ao tema do vídeo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato exato, sem explicações:
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Transcrição:
{transcricao}
"""
    resposta = model.generate_content(prompt).text.strip()

    resultado = {"titulo": "", "resumo": "", "hashtags": ""}
    for linha in resposta.splitlines():
        if linha.startswith("TÍTULO:"):
            resultado["titulo"] = linha.replace("TÍTULO:", "").strip()
        elif linha.startswith("RESUMO:"):
            resultado["resumo"] = linha.replace("RESUMO:", "").strip()
        elif linha.startswith("HASHTAGS:"):
            resultado["hashtags"] = linha.replace("HASHTAGS:", "").strip()

    print(f"     ✅ Metadados gerados")
    return resultado


def salvar_descricao(transcricao: str, nome_base: str):
    """Gera e salva o arquivo de descrição do YouTube."""
    pasta_saida = Path(PASTA_SAIDA)
    pasta_saida.mkdir(parents=True, exist_ok=True)

    meta = gerar_metadados_youtube(transcricao)

    conteudo = "\n".join([
        "=" * 55,
        "  METADADOS PARA O YOUTUBE",
        "=" * 55,
        "",
        "📌 TÍTULO SUGERIDO:",
        f"   {meta['titulo']}",
        "",
        "📄 DESCRIÇÃO:",
        f"   {meta['resumo']}",
        "",
        RODAPE_DESCRICAO,
        "",
        "🏷️  HASHTAGS:",
        f"   {meta['hashtags']}",
        "",
        "=" * 55,
    ])

    caminho = str(pasta_saida / f"{nome_base}_youtube.txt")
    Path(caminho).write_text(conteudo, encoding="utf-8")
    print(f"     ✅ Descrição salva: {Path(caminho).name}")

    # Exibe no terminal também
    print()
    print("  " + "─" * 50)
    print(f"  📌 Título : {meta['titulo']}")
    print(f"  🏷️  Hashtags: {meta['hashtags']}")
    print("  " + "─" * 50)

    return caminho


# =============================================================
#  MENUS
# =============================================================

def selecionar_video(mp4s: list[Path], modo: str) -> Path | None:
    """Exibe lista de vídeos e retorna o arquivo selecionado (apenas um)."""
    pasta_saida = Path(PASTA_SAIDA)

    print(f"\n  Arquivos disponíveis:\n")
    for i, f in enumerate(mp4s):
        if modo == "queimar":
            ass = pasta_saida / f"{f.stem}.ass"
            status = "  ✅ .ass ok" if ass.exists() else "  ⚠️  sem .ass"
            print(f"  [{i+1}] {f.name}{status}")
        else:
            print(f"  [{i+1}] {f.name}")

    print("=" * 55)

    while True:
        escolha = input("  Escolha (número): ").strip()
        if escolha.isdigit() and 1 <= int(escolha) <= len(mp4s):
            return mp4s[int(escolha) - 1]
        else:
            print("  ⚠️  Opção inválida.")


def menu_gerar_ass():
    print("\n" + "=" * 55)
    print("  [1] GERAR .ASS — TRANSCRIÇÃO")
    print("=" * 55)

    mp4s = sorted(Path(PASTA_ENTRADA).glob("*.mp4"))
    if not mp4s:
        print(f"  ⚠️  Nenhum .mp4 em: {PASTA_ENTRADA}")
        return

    f = selecionar_video(mp4s, modo="gerar")
    if not f:
        return

    print(f"\n  {'='*50}")
    print(f"  📝 {f.name}")
    print(f"  {'='*50}")
    ass = pipeline_gerar_ass(str(f))
    if ass:
        try:
            subprocess.Popen(["code", ass])
            print("     ✅ VSCode aberto com o .ass")
        except FileNotFoundError:
            print("     ℹ️  Abra o .ass manualmente no VSCode")

    print("\n  ✅ Transcrição concluída.")
    print("  👉 Revise o .ass e volte para escolher [2] Queimar\n")


def menu_queimar():
    print("\n" + "=" * 55)
    print("  [2] QUEIMAR LEGENDAS — GERAR SHORT")
    print("=" * 55)

    mp4s = sorted(Path(PASTA_ENTRADA).glob("*.mp4"))
    if not mp4s:
        print(f"  ⚠️  Nenhum .mp4 em: {PASTA_ENTRADA}")
        return

    f = selecionar_video(mp4s, modo="queimar")
    if not f:
        return

    pasta_saida = Path(PASTA_SAIDA)
    ass = pasta_saida / f"{f.stem}.ass"

    print(f"\n  {'='*50}")
    print(f"  📱 {f.name}")
    print(f"  {'='*50}")

    if not ass.exists():
        print(f"  ⚠️  .ass não encontrado — rode [1] primeiro.")
        return

    pipeline_queimar(str(f), str(ass))

    # Gera descrição com base no .ass transcrito
    transcricao = extrair_texto_do_ass(str(ass))
    salvar_descricao(transcricao, f.stem)

    os.startfile(str(pasta_saida))


def menu_tudo():
    print("\n" + "=" * 55)
    print("  [3] PIPELINE COMPLETO (sem pausa para revisão)")
    print("=" * 55)

    mp4s = sorted(Path(PASTA_ENTRADA).glob("*.mp4"))
    if not mp4s:
        print(f"  ⚠️  Nenhum .mp4 em: {PASTA_ENTRADA}")
        return

    f = selecionar_video(mp4s, modo="tudo")
    if not f:
        return

    pasta_saida = Path(PASTA_SAIDA)

    print(f"\n  {'='*50}")
    print(f"  🚀 {f.name}")
    print(f"  {'='*50}")

    ass = pipeline_gerar_ass(str(f))
    if ass:
        pipeline_queimar(str(f), ass)
        transcricao = extrair_texto_do_ass(ass)
        salvar_descricao(transcricao, f.stem)

    os.startfile(str(pasta_saida))


# =============================================================
#  MAIN
# =============================================================

def main():
    while True:
        print("\n" + "=" * 55)
        print("  APRESENTADOR — GERADOR DE SHORTS")
        print(f"  Entrada : {PASTA_ENTRADA}")
        print(f"  Saída   : {PASTA_SAIDA}")
        print(f"  Recorte : {MODO_RECORTE.upper()}")
        print("=" * 55)
        print()
        print("  [1] Gerar .ass  (transcreve + abre no VSCode)")
        print("  [2] Queimar     (converte 9:16 + queima .ass revisado)")
        print("  [3] Tudo de uma vez  (sem pausa para revisão)")
        print("  [0] Sair")
        print()

        op = input("  Opção: ").strip()

        if op == "1":
            menu_gerar_ass()
        elif op == "2":
            menu_queimar()
        elif op == "3":
            menu_tudo()
        elif op == "0":
            print("\n  Até mais!\n")
            break
        else:
            print("  ⚠️  Opção inválida.")


if __name__ == "__main__":
    main()
