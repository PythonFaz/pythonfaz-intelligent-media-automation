'\n=============================================================\n  LEGENDAS — LONGOS — PYTHONFAZ MEDIA\n=============================================================\nRecebe MP4 da pasta input\\ e queima legendas karaokê\nword-by-word sem alterar a proporção do vídeo.\n\nInput esperado em input\\:\n    *.mp4\n\nOutput gerado em output\\:\n    [nome]_legendado.mp4\n    [nome].ass            ← para revisão manual\n\nMenu:\n  [1] Gerar .ass   → transcreve e abre no VSCode para revisão\n  [2] Queimar      → queima o .ass revisado no vídeo\n  [3] Completo     → tudo sem pausa para revisão\n=============================================================\n'

import os
import re
import subprocess
import tempfile
import shutil
from pathlib import Path

from validador import (
    validar_para_legendas_longos,
    DIR_INPUT, DIR_OUTPUT, FONT_PRINCIPAL, get_key,
)

# =============================================================
#  CONFIG
# =============================================================

# Resolução usada apenas para calcular posição da legenda
# (não altera o vídeo — mantém a proporção original)
VIDEO_W = 1920
VIDEO_H = 1080

PALAVRAS_POR_GRUPO = 3
WHISPER_MODEL      = "small"

FONT_PATH       = str(FONT_PRINCIPAL)
FONT_SIZE       = 75
LEGENDA_Y_RATIO = 0.88   # mais baixo que nos Shorts

COR_PALAVRA_ATIVA  = "&H00FFFF&"
COR_PALAVRA_NORMAL = "&HFFFFFF&"
COR_CONTORNO       = "&H00000000&"
COR_SOMBRA         = "&HC0000000&"
CONTORNO           = 3

# =============================================================
#  TRANSCRIÇÃO E LEGENDAS
# =============================================================

def transcrever(video_path: str) -> list[dict]:
    import whisper
    print(f"  🔍 Transcrevendo: {Path(video_path).name}")
    audio_temp = os.path.join(tempfile.gettempdir(), "media_longo_temp.wav")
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


def obter_dimensoes(path: str) -> tuple[int, int]:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height", "-of", "csv=p=0", path]
    r = subprocess.run(cmd, capture_output=True, text=True)
    w, h = r.stdout.strip().split(",")
    return int(w), int(h)


def gerar_ass(palavras: list[dict], grupos: list[dict], video_w: int, video_h: int) -> str:
    nome_fonte = Path(FONT_PATH).stem
    y_pos = int(video_h * LEGENDA_Y_RATIO)
    cab = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {video_w}
PlayResY: {video_h}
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


# =============================================================
#  METADADOS YOUTUBE
# =============================================================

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


def gerar_metadados_youtube(ass_path: str, nome_base: str):
    """Gera título, resumo e hashtags com Gemini, permite revisão e salva."""
    try:
        from google import genai
        client = genai.Client(api_key=get_key("gemini", "api_key"))

        transcricao = extrair_texto_ass(ass_path)
        print("  🤖 Gerando metadados YouTube com Gemini...")

        def pedir_gemini(transcricao):
            return client.models.generate_content(model="gemini-2.5-flash", contents=f"""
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

        def parsear(resposta):
            meta = {"titulo": "", "resumo": "", "hashtags": ""}
            for linha in resposta.splitlines():
                if linha.startswith("TÍTULO:"):     meta["titulo"]   = linha.replace("TÍTULO:", "").strip()
                elif linha.startswith("RESUMO:"):   meta["resumo"]   = linha.replace("RESUMO:", "").strip()
                elif linha.startswith("HASHTAGS:"): meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()
            return meta

        meta = parsear(pedir_gemini(transcricao))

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
                novo = input("  Novo título (Enter = manter): ").strip()
                if novo: meta["titulo"] = novo
            elif op == "2":
                novo = input("  Nova descrição (Enter = manter): ").strip()
                if novo: meta["resumo"] = novo
            elif op == "3":
                novo = input("  Novas hashtags (Enter = manter): ").strip()
                if novo: meta["hashtags"] = novo
            elif op == "R":
                print("  🤖 Gerando nova sugestão...")
                meta = parsear(pedir_gemini(transcricao))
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
#  PIPELINES
# =============================================================

def pipeline_gerar_ass(arquivo: Path) -> str | None:
    ass_path = str(DIR_OUTPUT / f"{arquivo.stem}.ass")
    palavras = transcrever(str(arquivo))
    if not palavras:
        print("  ❌ Nenhuma palavra extraída.")
        return None

    # Usa dimensões reais do vídeo para o .ass
    video_w, video_h = obter_dimensoes(str(arquivo))
    print(f"  ✅ Dimensões detectadas: {video_w}x{video_h}")

    grupos = agrupar(palavras)
    Path(ass_path).write_text(gerar_ass(palavras, grupos, video_w, video_h), encoding="utf-8")
    print(f"  ✅ {len(grupos)} grupos — {Path(ass_path).name}")
    return ass_path


def pipeline_queimar(arquivo: Path, ass_path: str):
    saida = str(DIR_OUTPUT / f"{arquivo.stem}_legendado.mp4")

    print("  🎬 Queimando legendas no vídeo...")
    ass_temp = os.path.join(tempfile.gettempdir(), "media_longo_legendas.ass")
    shutil.copy(ass_path, ass_temp)
    ass_esc = ass_temp.replace("\\", "/").replace(":", "\\:")

    res = subprocess.run([
        "ffmpeg", "-y", "-i", str(arquivo),
        "-vf", f"ass='{ass_esc}'",
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        saida
    ], capture_output=True, text=True)

    if os.path.exists(ass_temp):
        os.remove(ass_temp)

    if res.returncode != 0:
        print("  ❌ Erro ao queimar legendas:")
        print(res.stderr[-2000:])
        return

    print(f"  ✅ Vídeo salvo: {Path(saida).name}")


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
        ass = DIR_OUTPUT / f"{f.stem}.ass"
        w, h = obter_dimensoes(str(f))
        status = "  ✅ .ass ok" if ass.exists() else ""
        print(f"  [{i+1}] {f.name}  ({w}x{h}){status}")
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
    print("  LEGENDAS — LONGOS")
    print(f"  Proporção original mantida  |  Whisper: {WHISPER_MODEL}")
    print("=" * 55)

    validar_para_legendas_longos()

    while True:
        print("\n  [1] Gerar .ass    (transcreve + abre no VSCode)")
        print("  [2] Queimar       (queima .ass revisado)")
        print("  [3] Completo      (tudo sem pausa para revisão)")
        print("  [0] Voltar")
        print()
        op = input("  Opção: ").strip()

        if op == "0":
            break

        elif op == "1":
            arquivos = listar_mp4s()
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
            arquivos = listar_mp4s()
            if not arquivos: continue
            arquivo = selecionar(arquivos)
            ass = str(DIR_OUTPUT / f"{arquivo.stem}.ass")
            if not Path(ass).exists():
                print("  ❌ .ass não encontrado — rode [1] primeiro.")
                continue
            pipeline_queimar(arquivo, ass)
            gerar_metadados_youtube(ass, arquivo.stem)
            os.startfile(str(DIR_OUTPUT))

        elif op == "3":
            arquivos = listar_mp4s()
            if not arquivos: continue
            arquivo = selecionar(arquivos)
            ass = pipeline_gerar_ass(arquivo)
            if ass:
                pipeline_queimar(arquivo, ass)
                gerar_metadados_youtube(ass, arquivo.stem)
                os.startfile(str(DIR_OUTPUT))

        else:
            print("  ⚠️  Opção inválida.")


if __name__ == "__main__":
    main()
