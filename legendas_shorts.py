'\n=============================================================\n  LEGENDAS — SHORTS 9:16 — PYTHONFAZ MEDIA\n=============================================================\nRecebe MP4 ou MP3 da pasta input\\, converte para 9:16 e\nqueima legendas karaokê word-by-word.\n\nInput esperado em input\\:\n    *.mp4  ou  *.mp3\n\nOutput gerado em output\\:\n    [nome]_short.mp4   ← vídeo 9:16 com legendas\n    [nome].ass         ← arquivo de legendas (para revisão)\n\nMenu:\n  [1] Gerar .ass   → transcreve e abre no VSCode para revisão\n  [2] Queimar      → converte 9:16 e queima o .ass revisado\n  [3] Completo     → tudo sem pausa para revisão\n=============================================================\n'

import os
import re
import subprocess
import tempfile
import shutil
from pathlib import Path

from validador import (
    validar_para_legendas_shorts,
    get_key, DIR_INPUT, DIR_OUTPUT, FONT_PRINCIPAL,
)

# =============================================================
#  CONFIG DE VÍDEO
# =============================================================

VIDEO_W = 1080
VIDEO_H = 1920

MODO_RECORTE       = "blur"   # blur | crop | pad
PALAVRAS_POR_GRUPO = 3
WHISPER_MODEL      = "small"

FONT_PATH       = str(FONT_PRINCIPAL)
FONT_SIZE       = 85
LEGENDA_Y_RATIO = 0.78

COR_PALAVRA_ATIVA  = "&H00FFFF&"
COR_PALAVRA_NORMAL = "&HFFFFFF&"
COR_CONTORNO       = "&H00000000&"
COR_SOMBRA         = "&HC0000000&"
CONTORNO           = 4

# =============================================================
#  TRANSCRIÇÃO
# =============================================================

def transcrever(video_path: str) -> list[dict]:
    import whisper
    print(f"  🔍 Transcrevendo: {Path(video_path).name}")
    audio_temp = os.path.join(tempfile.gettempdir(), "media_audio_temp.wav")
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
    print(f"  ✅ {len(palavras)} palavras extraídas")
    return palavras


def agrupar(palavras: list[dict]) -> list[dict]:
    grupos = []
    for i in range(0, len(palavras), PALAVRAS_POR_GRUPO):
        bloco = palavras[i:i+PALAVRAS_POR_GRUPO]
        grupos.append({"words": bloco, "start": bloco[0]["start"], "end": bloco[-1]["end"]})
    return grupos


def tempo_ass(s: float) -> str:
    h = int(s // 3600); m = int((s % 3600) // 60)
    sc = int(s % 60);   cs = int((s % 1) * 100)
    return f"{h}:{m:02d}:{sc:02d}.{cs:02d}"


def gerar_ass(palavras: list[dict], grupos: list[dict]) -> str:
    nome_fonte = Path(FONT_PATH).stem
    y_pos = int(VIDEO_H * LEGENDA_Y_RATIO)
    cab = f"""[Script Info]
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
        for idx_a, pa in enumerate(grupo["words"]):
            partes = []
            for idx, w in enumerate(grupo["words"]):
                if idx == idx_a:
                    partes.append(f"{{\\c{COR_PALAVRA_ATIVA}\\b1}}{w['word']}{{\\c{COR_PALAVRA_NORMAL}\\b0}}")
                else:
                    partes.append(w["word"])
            linhas.append(f"Dialogue: 0,{tempo_ass(pa['start'])},{tempo_ass(pa['end'])},Default,,0,0,0,,{' '.join(partes)}")
    return cab + "\n".join(linhas)


def extrair_texto_ass(ass_path: str) -> str:
    linhas = Path(ass_path).read_text(encoding="utf-8").splitlines()
    vistas = set(); palavras = []
    for linha in linhas:
        if not linha.startswith("Dialogue:"):
            continue
        partes = linha.split(",", 9)
        if len(partes) < 10:
            continue
        texto = re.sub(r"\{[^}]*\}", "", partes[9]).strip()
        for p in texto.split():
            if p not in vistas:
                vistas.add(p); palavras.append(p)
    return " ".join(palavras)


# =============================================================
#  RECORTE 9:16
# =============================================================

def obter_dimensoes(path: str) -> tuple[int, int]:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height", "-of", "csv=p=0", path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")
    return int(w), int(h)


def filtro_recorte(src_w: int, src_h: int) -> str:
    ratio_src  = src_w / src_h
    ratio_dest = VIDEO_W / VIDEO_H
    if MODO_RECORTE == "crop":
        if ratio_src > ratio_dest:
            return f"scale=-2:{VIDEO_H},crop={VIDEO_W}:{VIDEO_H}"
        return f"scale={VIDEO_W}:-2,crop={VIDEO_W}:{VIDEO_H}"
    elif MODO_RECORTE == "pad":
        return (f"scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=decrease,"
                f"pad={VIDEO_W}:{VIDEO_H}:(ow-iw)/2:(oh-ih)/2:black")
    else:  # blur
        fundo = (f"[0:v]scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,"
                 f"crop={VIDEO_W}:{VIDEO_H},boxblur=30:8,"
                 f"eq=brightness=-0.15:saturation=0.6[bg]")
        frente = f"[0:v]scale={VIDEO_W}:-2[fg]" if ratio_src > ratio_dest else f"[0:v]scale=-2:{VIDEO_H}[fg]"
        return f"{fundo};{frente};[bg][fg]overlay=(W-w)/2:(H-h)/2"


# =============================================================
#  SLIDESHOW DE IMAGENS
# =============================================================

IMAGENS_NOMES   = ["1.png", "2.png", "3.png"]   # imagens do conteúdo
APRESENTADOR_NOME      = "apresentador.png"                     # capa/fechamento
APRESENTADOR_DURACAO   = 1.5                             # segundos no início e no fim

TRANSICAO_TIPO     = "fade"   # crossfade — suave e neutro, funciona bem com qualquer imagem
TRANSICAO_DURACAO  = 0.35     # segundos de sobreposição entre um clipe e o próximo
SLIDESHOW_FPS      = 30       # fps fixo — necessário para o xfade encadear corretamente


def obter_duracao_audio(audio_path: str) -> float:
    """Retorna a duração em segundos de um arquivo de áudio/vídeo."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        audio_path,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return float(r.stdout.strip())


def imagem_para_9x16_temp(img_path: str, duracao: float, saida: str):
    """Converte uma imagem PNG para clipe 9:16 com fundo blur, duração fixa."""
    # fundo blur + imagem centralizada (igual ao modo blur do vídeo)
    filtro = (
        f"[0:v]scale={VIDEO_W}:{VIDEO_H}:force_original_aspect_ratio=increase,"
        f"crop={VIDEO_W}:{VIDEO_H},boxblur=30:8,"
        f"eq=brightness=-0.15:saturation=0.6[bg];"
        f"[0:v]scale={VIDEO_W}:-2[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2"
    )
    subprocess.run([
        "ffmpeg", "-y",
        "-loop", "1", "-i", img_path,
        "-filter_complex", filtro,
        "-t", str(duracao),
        "-r", str(SLIDESHOW_FPS),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        "-an", saida,
    ], capture_output=True, check=True)


def montar_slideshow_com_audio(arquivo: Path) -> str:
    """
    Verifica se as imagens existem, monta o slideshow 9:16 com apresentador.png
    no início e no fim, aplicando crossfade (xfade) entre cada clipe,
    combina com o áudio original e retorna o path do vídeo temporário
    resultante (substitui o 'temp' do pipeline normal).
    """
    apresentador_path = str(DIR_INPUT / APRESENTADOR_NOME)
    if not Path(apresentador_path).exists():
        raise FileNotFoundError(f"  ❌ {APRESENTADOR_NOME} não encontrado em input\\")

    imagens_encontradas = []
    for nome in IMAGENS_NOMES:
        p = DIR_INPUT / nome
        if p.exists():
            imagens_encontradas.append(str(p))
        else:
            print(f"  ⚠️  Imagem não encontrada (ignorada): {nome}")

    if not imagens_encontradas:
        raise FileNotFoundError("  ❌ Nenhuma imagem (1.png / 2.png / 3.png) encontrada em input\\")

    duracao_total = obter_duracao_audio(str(arquivo))
    # tempo disponível para as imagens do conteúdo (descontando apresentador início+fim)
    tempo_conteudo = duracao_total - (APRESENTADOR_DURACAO * 2)
    if tempo_conteudo <= 0:
        raise ValueError("  ❌ Áudio muito curto para encaixar o apresentador.png no início e no fim.")

    dur_por_imagem = tempo_conteudo / len(imagens_encontradas)

    # o xfade sobrepõe cada par de clipes em TRANSICAO_DURACAO segundos, o que encolhe
    # a duração final do vídeo. Compensamos distribuindo essa perda entre as imagens de
    # conteúdo, para que o vídeo final volte a bater com a duração do áudio original.
    num_transicoes = (len(imagens_encontradas) + 1)  # apresentador->img1, img->img, ..., img->apresentador
    perda_total = num_transicoes * TRANSICAO_DURACAO
    dur_por_imagem += perda_total / len(imagens_encontradas)

    # cada clipe precisa ser maior que a transição, senão o xfade "come" o clipe inteiro
    duracao_minima = TRANSICAO_DURACAO * 1.5
    if dur_por_imagem < duracao_minima or APRESENTADOR_DURACAO < duracao_minima:
        raise ValueError(
            f"  ❌ Duração de imagem/apresentador curta demais para transição de {TRANSICAO_DURACAO}s "
            f"(mínimo recomendado: {duracao_minima:.1f}s por clipe)."
        )

    tmpdir = tempfile.mkdtemp(prefix="media_slides_")

    # sequência final: apresentador + imagens do conteúdo + apresentador
    sequencia = [(apresentador_path, APRESENTADOR_DURACAO)]
    sequencia += [(img, dur_por_imagem) for img in imagens_encontradas]
    sequencia += [(apresentador_path, APRESENTADOR_DURACAO)]

    print(f"  🖼️  Montando slideshow com transição '{TRANSICAO_TIPO}' ({TRANSICAO_DURACAO}s): "
          f"apresentador({APRESENTADOR_DURACAO}s) + {len(imagens_encontradas)}×imagem({dur_por_imagem:.1f}s) + apresentador({APRESENTADOR_DURACAO}s)")

    # gera cada clipe individual
    clipes = []
    for idx, (img, dur) in enumerate(sequencia):
        clipe = os.path.join(tmpdir, f"slide_{idx}.mp4")
        imagem_para_9x16_temp(img, dur, clipe)
        clipes.append(clipe)

    # monta filter_complex encadeando xfade entre cada par de clipes consecutivos
    inputs_args = []
    for c in clipes:
        inputs_args += ["-i", c]

    filtro_partes = []
    duracao_acumulada = sequencia[0][1]
    label_atual = "0:v"
    for idx in range(1, len(clipes)):
        label_saida = "vout" if idx == len(clipes) - 1 else f"v{idx}"
        offset = duracao_acumulada - TRANSICAO_DURACAO
        filtro_partes.append(
            f"[{label_atual}][{idx}:v]xfade=transition={TRANSICAO_TIPO}:"
            f"duration={TRANSICAO_DURACAO}:offset={offset:.3f}[{label_saida}]"
        )
        duracao_acumulada = duracao_acumulada + sequencia[idx][1] - TRANSICAO_DURACAO
        label_atual = label_saida

    filter_complex = ";".join(filtro_partes)

    video_sem_audio = os.path.join(tmpdir, "video_sem_audio.mp4")
    cmd = ["ffmpeg", "-y"] + inputs_args + [
        "-filter_complex", filter_complex,
        "-map", f"[{label_atual}]",
        "-r", str(SLIDESHOW_FPS),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18",
        video_sem_audio,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise subprocess.CalledProcessError(r.returncode, cmd, output=r.stdout, stderr=r.stderr)

    # combinar com o áudio original
    saida_slideshow = os.path.join(tmpdir, "slideshow_com_audio.mp4")
    subprocess.run([
        "ffmpeg", "-y",
        "-i", video_sem_audio,
        "-i", str(arquivo),
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", saida_slideshow,
    ], capture_output=True, check=True)

    print(f"  ✅ Slideshow montado com transições ({duracao_acumulada:.1f}s de vídeo)")
    return saida_slideshow, tmpdir


def perguntar_usar_imagens() -> bool:
    """Pergunta interativamente se deve usar imagens. Default = não."""
    resp = input("\n  Deseja utilizar as imagens? [s/N]: ").strip().lower()
    return resp == "s"


# =============================================================
#  PIPELINES
# =============================================================

def pipeline_gerar_ass(arquivo: Path) -> str | None:
    ass_path = str(DIR_OUTPUT / f"{arquivo.stem}.ass")
    palavras = transcrever(str(arquivo))
    if not palavras:
        print("  ❌ Nenhuma palavra extraída.")
        return None
    grupos = agrupar(palavras)
    Path(ass_path).write_text(gerar_ass(palavras, grupos), encoding="utf-8")
    print(f"  ✅ {len(grupos)} grupos — {Path(ass_path).name}")
    return ass_path


def pipeline_queimar(arquivo: Path, ass_path: str, temp_externo: str | None = None):
    nome = arquivo.stem
    saida = str(DIR_OUTPUT / f"{nome}_short.mp4")
    _tmpdir_slideshow = None  # diretório temporário do slideshow (para limpeza)

    if temp_externo:
        # Slideshow já montado — pula etapa de conversão
        temp = temp_externo
        print("  [1/2] Usando slideshow de imagens já montado...")
        print("  ✅ 9:16 gerado (via slideshow)")
    else:
        temp = os.path.join(tempfile.gettempdir(), f"{nome}_9x16_temp.mp4")

        # Etapa 1: converter para 9:16 (pula se já for mp3 — cria vídeo de imagem estática)
        print(f"  [1/2] Convertendo para 9:16 (modo: {MODO_RECORTE})...")

        if arquivo.suffix.lower() == ".mp3":
            # MP3: cria vídeo preto 9:16 com o áudio (áudio original preservado, sem recodificar)
            res = subprocess.run([
                "ffmpeg", "-y",
                "-f", "lavfi", "-i", f"color=c=black:s={VIDEO_W}x{VIDEO_H}:r=30",
                "-i", str(arquivo),
                "-c:v", "libx264", "-c:a", "copy",
                "-shortest", "-preset", "fast", "-crf", "18",
                temp
            ], capture_output=True, text=True)
        else:
            src_w, src_h = obter_dimensoes(str(arquivo))
            print(f"     {src_w}x{src_h} → {VIDEO_W}x{VIDEO_H}")
            filtro = filtro_recorte(src_w, src_h)
            flag = "-filter_complex" if MODO_RECORTE == "blur" else "-vf"
            res = subprocess.run([
                "ffmpeg", "-y", "-i", str(arquivo),
                flag, filtro,
                "-c:v", "libx264", "-c:a", "copy",
                "-preset", "fast", "-crf", "18", temp
            ], capture_output=True, text=True)

        if res.returncode != 0:
            print("  ❌ Erro ao converter:")
            print(res.stderr[-2000:])
            return
        print("  ✅ 9:16 gerado")

    # Etapa 2: queimar legendas
    print("  [2/2] Queimando legendas...")
    ass_temp = os.path.join(tempfile.gettempdir(), "media_legendas_temp.ass")
    shutil.copy(ass_path, ass_temp)
    ass_esc = ass_temp.replace("\\", "/").replace(":", "\\:")

    res = subprocess.run([
        "ffmpeg", "-y", "-i", temp,
        "-vf", f"ass='{ass_esc}'",
        "-c:v", "libx264",
        *(["-c:a", "aac", "-b:a", "192k"] if temp_externo else ["-c:a", "copy"]),
        "-preset", "fast", "-crf", "18", saida
    ], capture_output=True, text=True)

    # limpeza: remove temp apenas se foi gerado aqui (não o slideshow externo)
    files_to_remove = [ass_temp]
    if not temp_externo:
        files_to_remove.append(temp)
    for f in files_to_remove:
        if os.path.exists(f):
            os.remove(f)

    if res.returncode != 0:
        print("  ❌ Erro ao queimar legendas:")
        print(res.stderr[-2000:])
        return

    print(f"  ✅ Short salvo: {Path(saida).name}")


def gerar_metadados_youtube(ass_path: str, nome_base: str):
    """Gera título, resumo e hashtags com Gemini, permite revisão e salva."""
    try:
        from google import genai
        client = genai.Client(api_key=get_key("gemini", "api_key"))

        transcricao = extrair_texto_ass(ass_path)
        print("  🤖 Gerando metadados YouTube com Gemini...")

        resposta = client.models.generate_content(model="gemini-2.5-flash", contents=f"""
Você é especialista em SEO para YouTube para conteúdo audiovisual.
Com base na transcrição abaixo, gere:

1. TÍTULO: curto, direto, impactante. Máximo 60 caracteres. Sem aspas.
2. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta.
3. HASHTAGS: 8 hashtags relevantes. Use termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato, sem explicações:
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Transcrição:
{transcricao}
""").text.strip()

        meta = {"titulo": "", "resumo": "", "hashtags": ""}
        for linha in resposta.splitlines():
            if linha.startswith("TÍTULO:"):     meta["titulo"]   = linha.replace("TÍTULO:", "").strip()
            elif linha.startswith("RESUMO:"):   meta["resumo"]   = linha.replace("RESUMO:", "").strip()
            elif linha.startswith("HASHTAGS:"): meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()

        # ── Revisão interativa ────────────────────────────────
        while True:
            print("\n  " + "=" * 53)
            print("  REVISÃO DOS METADADOS")
            print("  " + "=" * 53)
            print(f"\n  [1] Título   : {meta['titulo']}")
            print(f"\n  [2] Descrição: {meta['resumo']}")
            print(f"\n  [3] Hashtags : {meta['hashtags']}")
            print("\n  " + "─" * 53)
            print("  Enter = confirmar e salvar")
            print("  1 / 2 / 3 = editar campo")
            print("  R = pedir nova sugestão ao Gemini")
            print("  " + "─" * 53)

            op = input("  Opção: ").strip().upper()

            if op == "":
                break
            elif op == "1":
                novo = input(f"  Novo título (Enter = manter): ").strip()
                if novo:
                    meta["titulo"] = novo
            elif op == "2":
                novo = input(f"  Nova descrição (Enter = manter): ").strip()
                if novo:
                    meta["resumo"] = novo
            elif op == "3":
                novo = input(f"  Novas hashtags (Enter = manter): ").strip()
                if novo:
                    meta["hashtags"] = novo
            elif op == "R":
                print("  🤖 Gerando nova sugestão...")
                resposta = client.models.generate_content(model="gemini-2.5-flash", contents=f"""
Você é especialista em SEO para YouTube para conteúdo audiovisual.
Com base na transcrição abaixo, gere uma NOVA sugestão diferente da anterior:

1. TÍTULO: curto, direto, impactante. Máximo 60 caracteres. Sem aspas.
2. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta.
3. HASHTAGS: 8 hashtags relevantes. Use termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato, sem explicações:
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Transcrição:
{transcricao}
""").text.strip()
                for linha in resposta.splitlines():
                    if linha.startswith("TÍTULO:"):     meta["titulo"]   = linha.replace("TÍTULO:", "").strip()
                    elif linha.startswith("RESUMO:"):   meta["resumo"]   = linha.replace("RESUMO:", "").strip()
                    elif linha.startswith("HASHTAGS:"): meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()
            else:
                print("  ⚠️  Opção inválida.")

        # ── Salva ─────────────────────────────────────────────
        RODAPE = ("✅ INSCREVA-SE NO CANAL:\n"
                  "\n"
                  "\n"
                  "")

        conteudo = "\n".join([
            "=" * 55, "  METADADOS PARA O YOUTUBE", "=" * 55, "",
            "📌 TÍTULO SUGERIDO:", f"   {meta['titulo']}", "",
            "📄 DESCRIÇÃO:", f"   {meta['resumo']}", "", RODAPE, "",
            "🏷️  HASHTAGS:", f"   {meta['hashtags']}", "", "=" * 55,
        ])
        caminho = DIR_OUTPUT / f"{nome_base}_youtube.txt"
        caminho.write_text(conteudo, encoding="utf-8")

        print(f"\n  ✅ Metadados salvos: {caminho.name}")

    except Exception as e:
        print(f"  ⚠️  Gemini indisponível: {e}")
        print("  ℹ️  Metadados YouTube não gerados.")


# =============================================================
#  MENU
# =============================================================

def listar_arquivos() -> list[Path]:
    arquivos = sorted(
        [f for f in DIR_INPUT.iterdir()
         if f.is_file() and f.suffix.lower() in (".mp4", ".mp3")]
    )
    if not arquivos:
        print(f"  ⚠️  Nenhum MP4/MP3 em input\\")
        return []
    print(f"\n  Arquivos em input\\:\n")
    for i, f in enumerate(arquivos):
        ass = DIR_OUTPUT / f"{f.stem}.ass"
        status = "  ✅ .ass ok" if ass.exists() else ""
        print(f"  [{i+1}] {f.name}{status}")
    print("=" * 55)
    return arquivos


def selecionar(arquivos: list[Path]) -> Path | None:
    while True:
        op = input("  Escolha (número): ").strip()
        if op.isdigit() and 1 <= int(op) <= len(arquivos):
            return arquivos[int(op) - 1]
        print("  ⚠️  Opção inválida.")


def main():
    print("\n" + "=" * 55)
    print("  LEGENDAS — SHORTS 9:16")
    print(f"  Recorte : {MODO_RECORTE.upper()}  |  Modelo Whisper: {WHISPER_MODEL}")
    print("=" * 55)

    validar_para_legendas_shorts()

    while True:
        print("\n  [1] Gerar .ass    (transcreve + abre no VSCode)")
        print("  [2] Queimar       (9:16 + queima .ass revisado + metadados)")
        print("  [3] Completo      (tudo sem pausa para revisão)")
        print("  [0] Voltar")
        print()
        op = input("  Opção: ").strip()

        if op == "0":
            break

        elif op == "1":
            arquivos = listar_arquivos()
            if not arquivos: continue
            arquivo = selecionar(arquivos)
            ass = pipeline_gerar_ass(arquivo)
            if ass:
                try:
                    subprocess.Popen(["code", ass])
                    print("  ✅ VSCode aberto com o .ass")
                except FileNotFoundError:
                    print(f"  ℹ️  Abra manualmente: {ass}")

        elif op == "2":
            arquivos = listar_arquivos()
            if not arquivos: continue
            arquivo = selecionar(arquivos)
            ass = str(DIR_OUTPUT / f"{arquivo.stem}.ass")
            if not Path(ass).exists():
                print("  ❌ .ass não encontrado — rode [1] primeiro.")
                continue
            temp_ext = None
            tmpdir_ext = None
            if perguntar_usar_imagens():
                try:
                    temp_ext, tmpdir_ext = montar_slideshow_com_audio(arquivo)
                except (FileNotFoundError, ValueError, subprocess.CalledProcessError) as e:
                    print(f"  ❌ Erro no slideshow: {e}")
                    continue
            pipeline_queimar(arquivo, ass, temp_externo=temp_ext)
            if tmpdir_ext and os.path.isdir(tmpdir_ext):
                shutil.rmtree(tmpdir_ext, ignore_errors=True)
            gerar_metadados_youtube(ass, arquivo.stem)
            os.startfile(str(DIR_OUTPUT))

        elif op == "3":
            arquivos = listar_arquivos()
            if not arquivos: continue
            arquivo = selecionar(arquivos)
            temp_ext = None
            tmpdir_ext = None
            if perguntar_usar_imagens():
                try:
                    temp_ext, tmpdir_ext = montar_slideshow_com_audio(arquivo)
                except (FileNotFoundError, ValueError, subprocess.CalledProcessError) as e:
                    print(f"  ❌ Erro no slideshow: {e}")
                    continue
            ass = pipeline_gerar_ass(arquivo)
            if ass:
                pipeline_queimar(arquivo, ass, temp_externo=temp_ext)
                if tmpdir_ext and os.path.isdir(tmpdir_ext):
                    shutil.rmtree(tmpdir_ext, ignore_errors=True)
                gerar_metadados_youtube(ass, arquivo.stem)
                os.startfile(str(DIR_OUTPUT))

        else:
            print("  ⚠️  Opção inválida.")


if __name__ == "__main__":
    main()
