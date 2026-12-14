'\n=============================================================\n  ANALISAR CORTES - PYTHONFAZ MEDIA\n=============================================================\nTranscreve um video do YouTube ou MP4 local, analisa com\nGemini e sugere os melhores momentos para corte — sem fazer\nos recortes, apenas indicando a minutagem e gerando um Word\ncom titulo, resumo e descricao de cada sugestao.\n\nInput esperado em input\\:\n    recortar.txt   com URL + inicio + fim  (YouTube)\n    OU\n    *.mp4          video local\n\nOutput gerado em output\\:\n    [nome]_cortes.docx   relatorio Word com sugestoes\n\nFormato do recortar.txt:\n    url: https://www.youtube.com/watch?v=XXXX\n    inicio: 00:00\n    fim: 45:00\n=============================================================\n'

import os
import re
import json
import subprocess
import tempfile
from pathlib import Path

from validador import (
    validar_ffmpeg, validar_modulos, validar_pasta_output,
    get_key, DIR_INPUT, DIR_OUTPUT,
)

# =============================================================
#  CONFIG
# =============================================================

WHISPER_MODEL      = "small"
ARQUIVO_INPUT      = "recortar.txt"

# Duracao minima e maxima de cada sugestao (em minutos)
DUR_MIN_SHORT      = 0.5    # 30 segundos
DUR_MAX_SHORT      = 1.5    # 1 min 30 seg
DUR_MIN_LONGO      = 3.0    # 3 minutos
DUR_MAX_LONGO      = 12.0   # 12 minutos

# Quantas sugestoes de cada tipo gerar
QTD_SHORTS         = 5
QTD_LONGOS         = 3

# =============================================================
#  VALIDACAO
# =============================================================

def validar():
    print("\n  Validando ambiente...\n")
    validar_ffmpeg()
    validar_modulos(["yt_dlp", "whisper", "docx"])
    get_key("gemini", "api_key")
    validar_pasta_output()
    print()

# =============================================================
#  LER INPUT
# =============================================================

def ler_recortar_txt() -> dict | None:
    caminho = DIR_INPUT / ARQUIVO_INPUT
    if not caminho.exists():
        return None
    conteudo = caminho.read_text(encoding="utf-8")
    dados = {}
    for linha in conteudo.splitlines():
        linha = linha.strip()
        if linha.startswith("url:"):
            dados["url"] = linha.replace("url:", "").strip()
        elif linha.startswith("inicio:"):
            dados["inicio"] = linha.replace("inicio:", "").strip()
        elif linha.startswith("fim:"):
            dados["fim"] = linha.replace("fim:", "").strip()
    return dados if dados.get("url") else None


def buscar_mp4() -> Path | None:
    mp4s = sorted([f for f in DIR_INPUT.iterdir()
                   if f.is_file() and f.suffix.lower() == ".mp4"])
    return mp4s[0] if mp4s else None


def tempo_para_segundos(t: str) -> float:
    partes = t.strip().split(":")
    if len(partes) == 2:
        return int(partes[0]) * 60 + float(partes[1])
    elif len(partes) == 3:
        return int(partes[0]) * 3600 + int(partes[1]) * 60 + float(partes[2])
    return float(t)


def seg_para_str(s: float) -> str:
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sc = int(s % 60)
    if h > 0:
        return f"{h:02d}:{m:02d}:{sc:02d}"
    return f"{m:02d}:{sc:02d}"


def extrair_transcricao_trecho(segmentos: list[dict], inicio_str: str, fim_str: str) -> str:
    """Retorna os segmentos da transcricao que se encaixam no intervalo inicio-fim."""
    ini_s = tempo_para_segundos(inicio_str)
    fim_s = tempo_para_segundos(fim_str)
    trechos = []
    for seg in segmentos:
        # Inclui segmentos que tenham qualquer sobreposicao com o intervalo
        if seg["end"] >= ini_s and seg["start"] <= fim_s:
            trechos.append(seg["texto"])
    return " ".join(trechos).strip() or "(trecho nao encontrado na transcricao)"


def slug(texto: str) -> str:
    s = re.sub(r"[^\w\s-]", "", texto.lower())
    s = re.sub(r"[\s_-]+", "_", s)
    return s[:40].strip("_")

# =============================================================
#  DOWNLOAD E RECORTE PARA ANALISE
# =============================================================

def baixar_video(url: str, destino: str) -> str:
    import yt_dlp
    print(f"  Baixando video do YouTube...")
    opcoes = {
        "format":      "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "outtmpl":     destino,
        "quiet":       True,
        "no_warnings": True,
    }
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(url, download=True)
        titulo = info.get("title", "video")
    print(f"  Titulo: {titulo}")
    return titulo


def recortar_trecho(origem: str, destino: str, inicio: str, fim: str):
    dur_s = tempo_para_segundos(fim) - tempo_para_segundos(inicio)
    print(f"  Recortando {inicio} -> {fim} ({dur_s:.0f}s) para analise...")
    subprocess.run([
        "ffmpeg", "-y",
        "-ss", str(tempo_para_segundos(inicio)),
        "-i", origem,
        "-t", str(dur_s),
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "23",
        destino
    ], capture_output=True)

# =============================================================
#  TRANSCRICAO
# =============================================================

def transcrever(video_path: str) -> list[dict]:
    import whisper
    print(f"  Transcrevendo com Whisper ({WHISPER_MODEL})...")

    audio_temp = os.path.join(tempfile.gettempdir(), "media_cortes_audio.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-acodec", "pcm_s16le", audio_temp
    ], capture_output=True)

    model = whisper.load_model(WHISPER_MODEL)
    resultado = model.transcribe(audio_temp, language="pt", verbose=False)

    if os.path.exists(audio_temp):
        os.remove(audio_temp)

    segmentos = []
    for seg in resultado["segments"]:
        segmentos.append({
            "texto": seg["text"].strip(),
            "start": seg["start"],
            "end":   seg["end"],
        })

    print(f"  {len(segmentos)} segmentos transcritos")
    return segmentos

# =============================================================
#  ANALISE COM GEMINI
# =============================================================

def analisar_cortes(segmentos: list[dict]) -> dict:
    from google import genai
    print("  Analisando melhores momentos com Gemini...")

    client = genai.Client(api_key=get_key("gemini", "api_key"))

    # Timestamps relativos ao trecho recortado (comeca em 00:00)
    transcricao = "\n".join(
        f"[{seg_para_str(s['start'])} - {seg_para_str(s['end'])}] {s['texto']}"
        for s in segmentos
    )

    prompt = f"""
Voce e editor de conteudo audiovisual para conteúdo audiovisual.
Analise a transcricao abaixo e sugira os melhores momentos para corte de video.

Gere EXATAMENTE {QTD_SHORTS} sugestoes para SHORTS (entre {DUR_MIN_SHORT:.0f} e {DUR_MAX_SHORT*60:.0f} segundos)
e EXATAMENTE {QTD_LONGOS} sugestoes para VIDEOS LONGOS (entre {DUR_MIN_LONGO:.0f} e {DUR_MAX_LONGO:.0f} minutos).

Criterios de selecao:
- Momentos de maior impacto, polemica ou clareza
- Respostas completas e auto-contidas (comecam e terminam com sentido)
- Shorts: frases de efeito, respostas diretas e impactantes
- Longos: debates aprofundados, argumentos completos, revelacoes

Para cada sugestao, retorne APENAS JSON valido neste formato (sem markdown):
{{
  "shorts": [
    {{
      "ordem": 1,
      "titulo": "Titulo provocante e de impacto (max 60 chars)",
      "inicio": "MM:SS",
      "fim": "MM:SS",
      "duracao_min": 1.2,
      "resumo": "O que acontece neste trecho em 2-3 frases.",
      "descricao_youtube": "Descricao para o YouTube de 3-4 linhas, linguagem jovem e direta.",
      "motivo": "Por que este e um bom corte?"
    }}
  ],
  "longos": [
    {{
      "ordem": 1,
      "titulo": "Titulo provocante e de impacto (max 60 chars)",
      "inicio": "MM:SS",
      "fim": "MM:SS",
      "duracao_min": 5.5,
      "resumo": "O que acontece neste trecho em 2-3 frases.",
      "descricao_youtube": "Descricao para o YouTube de 3-4 linhas, linguagem jovem e direta.",
      "motivo": "Por que este e um bom corte?"
    }}
  ]
}}

Transcricao:
{transcricao}
"""

    resposta = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt
    ).text.strip()

    # Remove markdown se vier
    resposta = re.sub(r"^```json\s*", "", resposta, flags=re.MULTILINE)
    resposta = re.sub(r"^```\s*",     "", resposta, flags=re.MULTILINE)
    resposta = re.sub(r"\s*```$",     "", resposta.strip())

    try:
        dados = json.loads(resposta)
        shorts = dados.get("shorts", [])
        longos = dados.get("longos", [])
        print(f"  {len(shorts)} sugestoes de Shorts | {len(longos)} sugestoes de Videos Longos")
        return dados
    except Exception as e:
        print(f"  Erro ao parsear JSON: {e}")
        print(f"  Resposta:\n{resposta[:300]}")
        return {"shorts": [], "longos": []}

# =============================================================
#  GERAR WORD
# =============================================================

def gerar_word(dados: dict, titulo_video: str, inicio: str, fim: str, nome_base: str,
               segmentos: list[dict] = None) -> str:
    from docx import Document
    from docx.shared import Pt, RGBColor, Inches
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

    doc = Document()

    # Margens
    for section in doc.sections:
        section.top_margin    = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin   = Inches(1)
        section.right_margin  = Inches(1)

    # Estilos base
    estilo = doc.styles["Normal"]
    estilo.font.name = "Arial"
    estilo.font.size = Pt(11)

    VERMELHO  = RGBColor(0xC0, 0x00, 0x00)
    AZUL      = RGBColor(0x1F, 0x4E, 0x79)
    CINZA     = RGBColor(0x60, 0x60, 0x60)
    PRETO     = RGBColor(0x00, 0x00, 0x00)
    AMARELO_F = "FFF2CC"
    AZUL_F    = "DEEAF1"
    VERMELHO_F= "FCE4D6"

    def add_par(texto="", bold=False, italic=False, size=11,
                cor=PRETO, align=WD_ALIGN_PARAGRAPH.LEFT,
                space_before=0, space_after=6):
        p = doc.add_paragraph()
        p.alignment = align
        p.paragraph_format.space_before = Pt(space_before)
        p.paragraph_format.space_after  = Pt(space_after)
        if texto:
            run = p.add_run(texto)
            run.bold   = bold
            run.italic = italic
            run.font.size  = Pt(size)
            run.font.color.rgb = cor
        return p

    def add_separador(cor_hex="C00000"):
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after  = Pt(4)
        pPr = p._p.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), cor_hex)
        pBdr.append(bottom)
        pPr.append(pBdr)

    def add_campo(label: str, valor: str, cor_label=AZUL):
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(4)
        run_l = p.add_run(f"{label}  ")
        run_l.bold = True
        run_l.font.size = Pt(10)
        run_l.font.color.rgb = cor_label
        run_v = p.add_run(valor)
        run_v.font.size = Pt(10)
        run_v.font.color.rgb = PRETO

    def add_bloco_colorido(texto: str, fill_hex: str):
        """Paragrafo com fundo colorido simulado via shading."""
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after  = Pt(8)
        run = p.add_run(texto)
        run.font.size = Pt(10)
        # Shading no paragrafo
        pPr = p._p.get_or_add_pPr()
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"),   "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"),  fill_hex)
        pPr.append(shd)
        return p

    # ── CABECALHO ─────────────────────────────────────────────
    cab = doc.add_paragraph()
    cab.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = cab.add_run("SUGESTOES DE CORTE")
    r.bold = True; r.font.size = Pt(20); r.font.color.rgb = VERMELHO

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r2 = sub.add_run("PythonFaz Media")
    r2.font.size = Pt(12); r2.font.color.rgb = CINZA

    add_separador("C00000")

    add_campo("Video    :", titulo_video, AZUL)
    add_campo("Trecho   :", f"{inicio}  ate  {fim}", AZUL)
    add_campo("Gerado em:", __import__('datetime').datetime.now().strftime("%d/%m/%Y %H:%M"), AZUL)

    add_separador("C00000")
    doc.add_paragraph()

    # ── SECAO SHORTS ──────────────────────────────────────────
    add_par("SUGESTOES PARA SHORTS", bold=True, size=15,
            cor=VERMELHO, space_before=6, space_after=4)
    add_par(f"Duracao ideal: {DUR_MIN_SHORT*60:.0f}s a {DUR_MAX_SHORT*60:.0f}s  |  "
            f"{QTD_SHORTS} sugestoes", italic=True, size=10, cor=CINZA, space_after=8)

    for s in dados.get("shorts", []):
        # Numero e titulo
        add_par(f"SHORT {s.get('ordem', '?')} — {s.get('titulo', '')}",
                bold=True, size=13, cor=VERMELHO, space_before=10, space_after=2)

        # Minutagem em destaque
        ini  = s.get("inicio", "")
        fim_ = s.get("fim", "")
        dur  = s.get("duracao_min", 0)
        add_bloco_colorido(
            f"  Inicio: {ini}   |   Fim: {fim_}   |   Duracao: {dur:.1f} min ({dur*60:.0f}s)",
            AMARELO_F
        )

        add_campo("Resumo     :", s.get("resumo", ""), AZUL)
        add_campo("Descricao  :", s.get("descricao_youtube", ""), AZUL)
        add_campo("Por que?   :", s.get("motivo", ""), CINZA)
        if segmentos:
            transcricao_trecho = extrair_transcricao_trecho(segmentos, ini, fim_)
            add_campo("Transcricao:", transcricao_trecho, CINZA)
        add_separador("E7E6E6")

    doc.add_paragraph()

    # ── SECAO VIDEOS LONGOS ───────────────────────────────────
    add_par("SUGESTOES PARA VIDEOS LONGOS", bold=True, size=15,
            cor=AZUL, space_before=12, space_after=4)
    add_par(f"Duracao ideal: {DUR_MIN_LONGO:.0f} a {DUR_MAX_LONGO:.0f} minutos  |  "
            f"{QTD_LONGOS} sugestoes", italic=True, size=10, cor=CINZA, space_after=8)

    for v in dados.get("longos", []):
        add_par(f"LONGO {v.get('ordem', '?')} — {v.get('titulo', '')}",
                bold=True, size=13, cor=AZUL, space_before=10, space_after=2)

        ini  = v.get("inicio", "")
        fim_ = v.get("fim", "")
        dur  = v.get("duracao_min", 0)
        add_bloco_colorido(
            f"  Inicio: {ini}   |   Fim: {fim_}   |   Duracao: {dur:.1f} min",
            AZUL_F
        )

        add_campo("Resumo     :", v.get("resumo", ""), AZUL)
        add_campo("Descricao  :", v.get("descricao_youtube", ""), AZUL)
        add_campo("Por que?   :", v.get("motivo", ""), CINZA)
        if segmentos:
            transcricao_trecho = extrair_transcricao_trecho(segmentos, ini, fim_)
            add_campo("Transcricao:", transcricao_trecho, CINZA)
        add_separador("E7E6E6")

    # ── RODAPE ────────────────────────────────────────────────
    doc.add_paragraph()
    add_separador("C00000")
    add_par("PythonFaz Media  |  Gerado automaticamente com Whisper + Gemini AI",
            italic=True, size=8, cor=CINZA,
            align=WD_ALIGN_PARAGRAPH.CENTER)

    # Salva
    caminho = str(DIR_OUTPUT / f"{nome_base}_cortes.docx")
    doc.save(caminho)
    print(f"  Word salvo: {Path(caminho).name}")
    return caminho

# =============================================================
#  EXIBIR RESUMO NO TERMINAL
# =============================================================

def exibir_resumo(dados: dict):
    print("\n" + "=" * 55)
    print("  SUGESTOES GERADAS")
    print("=" * 55)

    print("\n  SHORTS:\n")
    for s in dados.get("shorts", []):
        dur = s.get("duracao_min", 0)
        print(f"  [{s.get('ordem','?')}] {s.get('inicio','')} - {s.get('fim','')}  ({dur*60:.0f}s)")
        print(f"      {s.get('titulo','')}")

    print("\n  VIDEOS LONGOS:\n")
    for v in dados.get("longos", []):
        dur = v.get("duracao_min", 0)
        print(f"  [{v.get('ordem','?')}] {v.get('inicio','')} - {v.get('fim','')}  ({dur:.1f} min)")
        print(f"      {v.get('titulo','')}")
    print()

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  ANALISAR CORTES - PYTHONFAZ MEDIA")
    print("=" * 55)

    validar()

    tmp_dir = tempfile.gettempdir()
    titulo  = "video"
    inicio  = "00:00"
    fim     = "00:00"

    # ── Detecta fonte de entrada ───────────────────────────────
    dados_txt = ler_recortar_txt()

    if dados_txt:
        # YouTube via recortar.txt
        url    = dados_txt["url"]
        inicio = dados_txt.get("inicio", "00:00")
        fim    = dados_txt.get("fim",    "00:00")

        print(f"\n  URL    : {url}")
        print(f"  Trecho : {inicio} -> {fim}\n")

        tmp_full    = os.path.join(tmp_dir, "media_cortes_full.mp4")
        tmp_trecho  = os.path.join(tmp_dir, "media_cortes_trecho.mp4")

        titulo = baixar_video(url, tmp_full)
        recortar_trecho(tmp_full, tmp_trecho, inicio, fim)

        video_path = tmp_trecho

    else:
        # MP4 local em input\
        mp4 = buscar_mp4()
        if not mp4:
            print("  Nenhum MP4 em input\\ e nenhum recortar.txt encontrado.")
            print("  Coloque um MP4 em input\\ ou crie o recortar.txt com a URL.")
            return

        print(f"\n  Arquivo : {mp4.name}\n")
        titulo = mp4.stem

        # Obtém duração total
        r = subprocess.run([
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(mp4)
        ], capture_output=True, text=True)
        dur_total = float(r.stdout.strip())
        fim = seg_para_str(dur_total)

        video_path = str(mp4)

    nome_base = slug(titulo)

    # ── Transcricao ───────────────────────────────────────────
    segmentos = transcrever(video_path)

    # Salva o trecho recortado em output\ para edicao manual (nao apaga)
    if dados_txt:
        import shutil
        if os.path.exists(video_path):
            destino_trecho = DIR_OUTPUT / f"{nome_base}_trecho.mp4"
            shutil.move(video_path, destino_trecho)
            print(f"  Trecho salvo em output: {destino_trecho.name}")
        if os.path.exists(tmp_full):
            os.remove(tmp_full)

    if not segmentos:
        print("  Nenhum segmento transcrito.")
        return

    # ── Analise com Gemini ────────────────────────────────────
    dados = analisar_cortes(segmentos)

    if not dados.get("shorts") and not dados.get("longos"):
        print("  Gemini nao retornou sugestoes.")
        return

    # ── Exibe no terminal ─────────────────────────────────────
    exibir_resumo(dados)

    # ── Gera Word ─────────────────────────────────────────────
    caminho_word = gerar_word(dados, titulo, inicio, fim, nome_base, segmentos=segmentos)

    # Abre o Word automaticamente
    os.startfile(caminho_word)
    os.startfile(str(DIR_OUTPUT))

    print("=" * 55)
    print("  Pronto!")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
