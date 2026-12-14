'\n=============================================================\n  RECORTAR ENTREVISTA - PYTHONFAZ MEDIA\n=============================================================\nBaixa um video do YouTube, recorta pelo trecho definido,\ntranscreve com Whisper, extrai perguntas e respostas com\nGemini e salva tudo em Word. Permite gerar clipes por par.\n\nInput esperado em input\\:\n    recortar.txt com o seguinte formato:\n    ─────────────────────────────────────\n    url: https://www.youtube.com/watch?v=XXXX\n    inicio: 02:30\n    fim: 05:45\n    ─────────────────────────────────────\n\nOutput gerado em output\\:\n    [titulo]_trecho.mp4       recorte do video\n    [titulo]_entrevista.docx  perguntas e respostas\n    [titulo]_par_01.mp4       clipes individuais (opcional)\n    [titulo]_par_02.mp4       ...\n\nRequisitos:\n    pip install yt-dlp openai-whisper python-docx google-genai\n    FFmpeg instalado e no PATH\n=============================================================\n'

import os
import re
import subprocess
import tempfile
from pathlib import Path

from validador import (
    validar_ffmpeg, validar_modulos, validar_pasta_output,
    validar_arquivo_input, get_key, DIR_INPUT, DIR_OUTPUT,
)

# =============================================================
#  CONFIG
# =============================================================

WHISPER_MODEL = "small"
ARQUIVO_INPUT = "recortar.txt"

# Segundos extras adicionados ao fim de cada clipe
SEGUNDOS_EXTRA_FINAL = 2

# Cookies do YouTube (evita bloqueios/403 e "Sign in to confirm").
# 1. Instale a extensao "Get cookies.txt LOCALLY" no navegador.
# 2. Faca login em youtube.com.
# 3. Clique na extensao e exporte os cookies do site youtube.com.
# 4. Salve o arquivo (ex: cookies.txt) e informe o caminho abaixo.
COOKIES_FILE = os.getenv("MEDIA_COOKIES_FILE") or None  # <-- AJUSTE se salvou em outro lugar

# Alternativa: ler cookies direto do navegador (exige o navegador fechado).
# Valores aceitos: "chrome", "firefox", "edge", "brave", "opera", "vivaldi", "safari"
# Para nao usar, deixe como None.
COOKIES_FROM_BROWSER = None

# =============================================================
#  VALIDACAO
# =============================================================

def validar():
    print("\n  Validando ambiente...\n")
    validar_arquivo_input(ARQUIVO_INPUT)
    validar_ffmpeg()
    validar_modulos(["yt_dlp", "whisper", "docx", "google.genai"])
    get_key("gemini", "api_key")
    validar_pasta_output()
    print()

# =============================================================
#  LER INPUT
# =============================================================

def ler_input() -> dict:
    caminho = DIR_INPUT / ARQUIVO_INPUT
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

    erros = []
    if not dados.get("url"):
        erros.append("'url' nao encontrada")
    if not dados.get("inicio"):
        erros.append("'inicio' nao encontrado")
    if not dados.get("fim"):
        erros.append("'fim' nao encontrado")

    if erros:
        print(f"\n  Erro no recortar.txt: {', '.join(erros)}")
        print("  Formato esperado:")
        print("    url: https://www.youtube.com/watch?v=XXXX")
        print("    inicio: 02:30")
        print("    fim: 05:45\n")
        raise SystemExit(1)

    return dados


def tempo_para_segundos(t: str) -> float:
    partes = t.strip().split(":")
    if len(partes) == 2:
        return int(partes[0]) * 60 + float(partes[1])
    elif len(partes) == 3:
        return int(partes[0]) * 3600 + int(partes[1]) * 60 + float(partes[2])
    return float(t)


def slug(texto: str) -> str:
    s = re.sub(r"[^\w\s-]", "", texto.lower())
    s = re.sub(r"[\s_-]+", "_", s)
    return s[:40].strip("_")

# =============================================================
#  DOWNLOAD E RECORTE
# =============================================================

def baixar_video(url: str, destino: str):
    import yt_dlp
    print(f"  Baixando video...")

    opcoes_base = {
        "outtmpl":     destino,
        "quiet":       True,
        "no_warnings": True,
        # Permite que o yt-dlp baixe o resolvedor de JS challenge (EJS) do
        # GitHub quando o YouTube exigir. Requer um runtime JS instalado
        # (ex: Deno) e acesso a github.com / githubusercontent.com.
        "remote_components": (["ejs:github"] if os.getenv("MEDIA_ALLOW_REMOTE_COMPONENTS") == "1" else []),
    }

    if COOKIES_FILE:
        if not os.path.exists(COOKIES_FILE):
            print(f"\n  Aviso: COOKIES_FILE aponta para um caminho que nao existe:")
            print(f"  {COOKIES_FILE}")
            print("  Corrija o caminho no topo do script antes de continuar.\n")
        else:
            print(f"  Usando cookies do arquivo: {COOKIES_FILE}")
        opcoes_base["cookiefile"] = COOKIES_FILE
    elif COOKIES_FROM_BROWSER:
        print(f"  Usando cookies do navegador: {COOKIES_FROM_BROWSER}")
        opcoes_base["cookiesfrombrowser"] = (COOKIES_FROM_BROWSER,)
    else:
        print("  Aviso: nenhum COOKIES_FILE ou COOKIES_FROM_BROWSER configurado.")
        print("  Se o YouTube pedir 'Sign in to confirm', configure um dos dois")
        print("  no topo do script.")

    # Tentativas em cascata: se a 1a der 403 (bloqueio comum do YouTube),
    # tenta variacoes de formato/cliente antes de desistir.
    tentativas = [
        {"format": "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"},
        {"format": "best"},
        {"format": "18"},
        {"format": "best", "extractor_args": {"youtube": {"player_client": ["ios"]}}},
    ]

    titulo = None
    for i, extra in enumerate(tentativas, start=1):
        opcoes = {**opcoes_base, **extra}
        try:
            with yt_dlp.YoutubeDL(opcoes) as ydl:
                info = ydl.extract_info(url, download=True)
                titulo = info.get("title", "video")
            break
        except yt_dlp.utils.DownloadError as e:
            msg = str(e)
            if "Could not copy" in msg and "cookie database" in msg:
                print("\n  Erro: nao foi possivel ler os cookies do navegador")
                print("  (arquivo travado por um processo em segundo plano, mesmo")
                print("  com o navegador 'fechado' - comum no Windows).")
                print("  Solucao recomendada: use COOKIES_FILE em vez de")
                print("  COOKIES_FROM_BROWSER. Exporte os cookies com a extensao")
                print("  'Get cookies.txt LOCALLY' e informe o caminho do arquivo")
                print("  na variavel COOKIES_FILE no topo do script.\n")
                raise SystemExit(1)
            elif "Sign in to confirm" in msg or "not a bot" in msg:
                print("\n  Erro: o YouTube pediu confirmacao de que voce nao e um robo.")
                print("  Configure COOKIES_FILE (recomendado) ou COOKIES_FROM_BROWSER")
                print("  no topo do script.\n")
                raise SystemExit(1)
            elif "403" in msg:
                if i < len(tentativas):
                    print(f"  Bloqueio 403 com essa opcao de formato, tentando alternativa {i+1}/{len(tentativas)}...")
                    continue
                else:
                    print("\n  Erro: YouTube bloqueou o download (403) em todas as")
                    print("  variacoes de formato tentadas. Isso costuma ser cookies")
                    print("  desatualizados ou yt-dlp desatualizado. Reexporte o")
                    print("  cookies.txt e rode: pip install -U yt-dlp\n")
                    raise SystemExit(1)
            else:
                raise SystemExit(1)

    if titulo is None:
        raise SystemExit(1)

    print(f"  Titulo: {titulo}")
    return titulo


def recortar_video(origem: str, destino: str, inicio: str, fim: str):
    dur_s = tempo_para_segundos(fim) - tempo_para_segundos(inicio)
    print(f"  Recortando {inicio} → {fim} ({dur_s:.0f}s)...")
    res = subprocess.run([
        "ffmpeg", "-y",
        "-ss", str(tempo_para_segundos(inicio)),
        "-i", origem,
        "-t",  str(dur_s),
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        destino
    ], capture_output=True, text=True)
    if res.returncode != 0:
        print(f"  Erro no FFmpeg:\n{res.stderr[-1000:]}")
        raise SystemExit(1)
    print(f"  Recorte salvo: {Path(destino).name}")


def recortar_par(origem: str, destino: str, inicio_s: float, fim_s: float):
    dur = (fim_s + SEGUNDOS_EXTRA_FINAL) - inicio_s
    res = subprocess.run([
        "ffmpeg", "-y",
        "-ss", str(inicio_s),
        "-i", origem,
        "-t",  str(dur),
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        destino
    ], capture_output=True, text=True)
    if res.returncode != 0:
        print(f"  Erro ao recortar par:\n{res.stderr[-500:]}")
        return False
    return True

# =============================================================
#  TRANSCRICAO
# =============================================================

def transcrever(video_path: str) -> list[dict]:
    import whisper
    print(f"  Transcrevendo com Whisper ({WHISPER_MODEL})...")

    audio_temp = os.path.join(tempfile.gettempdir(), "media_recorte_audio.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", video_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-acodec", "pcm_s16le", audio_temp
    ], capture_output=True)

    model = whisper.load_model(WHISPER_MODEL)
    resultado = model.transcribe(audio_temp, language="pt", word_timestamps=True)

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
#  EXTRACAO DE Q&A COM GEMINI
# =============================================================

def extrair_qa(segmentos: list[dict]) -> list[dict]:
    import json
    from google import genai
    print("  Extraindo perguntas e respostas com Gemini...")

    client = genai.Client(api_key=get_key("gemini", "api_key"))

    # Divide segmentos em blocos de 60 para evitar corte no JSON
    BLOCO = 60
    blocos = [segmentos[i:i+BLOCO] for i in range(0, len(segmentos), BLOCO)]
    print(f"  {len(segmentos)} segmentos divididos em {len(blocos)} bloco(s)")

    todos_pares = []
    offset_par  = 0

    for idx, bloco in enumerate(blocos):
        print(f"  Bloco {idx+1}/{len(blocos)}...", end=" ", flush=True)

        transcricao = "\n".join(
            f"[{s['start']:.1f}s - {s['end']:.1f}s] {s['texto']}"
            for s in bloco
        )

        prompt = f"""
Voce recebeu um trecho de transcricao de uma entrevista com timestamps.
Identifique os pares de pergunta e resposta presentes APENAS neste trecho.

Retorne SOMENTE um array JSON valido, sem markdown, sem explicacoes, sem texto extra.
Cada item deve ter exatamente estas chaves:
  par, pergunta, resposta, inicio_s, fim_s

Regras:
- "inicio_s" = timestamp de inicio da pergunta (numero float)
- "fim_s" = timestamp de fim da resposta (numero float)
- Se nao houver perguntas claras no trecho, retorne: []
- Respostas longas: resuma em ate 3 frases mantendo o sentido
- Retorne APENAS o JSON

Transcricao:
{transcricao}
"""

        try:
            resposta = client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text.strip()
            resposta = re.sub(r"^```json\s*", "", resposta, flags=re.MULTILINE)
            resposta = re.sub(r"^```\s*",     "", resposta, flags=re.MULTILINE)
            resposta = re.sub(r"\s*```$",     "", resposta.strip())
            resposta = resposta.strip()

            # Garante que termina com ]
            if not resposta.endswith("]"):
                ultimo = resposta.rfind("}")
                if ultimo != -1:
                    resposta = resposta[:ultimo+1] + "\n]"

            pares = json.loads(resposta)
            if not isinstance(pares, list):
                pares = []

            # Renumera pares com offset global
            for p in pares:
                offset_par += 1
                p["par"] = offset_par

            todos_pares.extend(pares)
            print(f"{len(pares)} par(es)")

        except Exception as e:
            print(f"erro: {e} — bloco ignorado")
            continue

    print(f"  Total: {len(todos_pares)} pares de Q&A identificados")
    return todos_pares

# =============================================================
#  GERAR WORD
# =============================================================

def gerar_word(pares: list[dict], titulo: str, inicio: str, fim: str) -> str:
    from docx import Document
    from docx.shared import Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

    doc = Document()

    # Estilos gerais
    estilo = doc.styles["Normal"]
    estilo.font.name = "Arial"
    estilo.font.size = Pt(11)

    # Cabecalho
    titulo_par = doc.add_paragraph()
    titulo_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = titulo_par.add_run("ENTREVISTA — PYTHONFAZ MEDIA")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run_sub = sub.add_run(f"{titulo}  |  Trecho: {inicio} - {fim}")
    run_sub.font.size = Pt(10)
    run_sub.font.color.rgb = RGBColor(0x60, 0x60, 0x60)

    doc.add_paragraph()

    # Pares Q&A
    for par in pares:
        n   = par.get("par", "?")
        p   = par.get("pergunta", "")
        r   = par.get("resposta", "")
        ini = par.get("inicio_s", 0)
        fim_par = par.get("fim_s", 0)

        def fmt_s(s):
            m = int(s // 60); sc = int(s % 60)
            return f"{m:02d}:{sc:02d}"

        # Numero e timestamp
        cabec = doc.add_paragraph()
        run_n = cabec.add_run(f"Par {n}   [{fmt_s(ini)} - {fmt_s(fim_par)}]")
        run_n.bold = True
        run_n.font.size = Pt(10)
        run_n.font.color.rgb = RGBColor(0x70, 0x70, 0x70)

        # Pergunta
        par_p = doc.add_paragraph()
        run_label_p = par_p.add_run("P:  ")
        run_label_p.bold = True
        run_label_p.font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
        run_label_p.font.size = Pt(11)
        run_texto_p = par_p.add_run(p)
        run_texto_p.font.size = Pt(11)

        # Resposta
        par_r = doc.add_paragraph()
        run_label_r = par_r.add_run("R:  ")
        run_label_r.bold = True
        run_label_r.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
        run_label_r.font.size = Pt(11)
        run_texto_r = par_r.add_run(r)
        run_texto_r.font.size = Pt(11)

        # Linha separadora (borda inferior no paragrafo vazio)
        sep = doc.add_paragraph()
        sep.paragraph_format.space_after = Pt(8)
        from docx.oxml.ns import qn
        from docx.oxml import OxmlElement
        pPr = sep._p.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "4")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "CCCCCC")
        pBdr.append(bottom)
        pPr.append(pBdr)

    caminho = str(DIR_OUTPUT / f"{slug(titulo)}_entrevista.docx")
    doc.save(caminho)
    print(f"  Word salvo: {Path(caminho).name}")
    return caminho

# =============================================================
#  MENU DE CLIPES
# =============================================================

def menu_clipes(pares: list[dict], video_recortado: str, nome_base: str):
    if not pares:
        print("  Nenhum par disponivel para recortar.")
        return

    print("\n" + "=" * 55)
    print("  GERAR CLIPES POR PAR")
    print("=" * 55)

    def fmt_s(s):
        m = int(s // 60); sc = int(s % 60)
        return f"{m:02d}:{sc:02d}"

    print("\n  Pares identificados:\n")
    for par in pares:
        n   = par.get("par", "?")
        ini = par.get("inicio_s", 0)
        fim = par.get("fim_s", 0)
        p   = par.get("pergunta", "")[:60]
        print(f"  [{n:02d}] {fmt_s(ini)} - {fmt_s(fim)}  |  {p}...")

    print(f"\n  [T] Gerar TODOS os clipes")
    print(f"  [0] Voltar sem gerar clipes")
    print("=" * 55)

    while True:
        op = input("  Escolha (numero, varios separados por virgula, ou T): ").strip().upper()

        if op == "0":
            return

        if op == "T":
            selecionados = pares
        else:
            nums = [x.strip() for x in op.split(",") if x.strip().isdigit()]
            selecionados = [p for p in pares if str(p.get("par", "")) in nums]
            if not selecionados:
                print("  Opcao invalida.")
                continue

        print()
        for par in selecionados:
            n   = par.get("par", "?")
            ini = par.get("inicio_s", 0)
            fim = par.get("fim_s", 0)
            destino = str(DIR_OUTPUT / f"{nome_base}_par_{n:02d}.mp4")
            print(f"  Recortando par {n:02d} ({fmt_s(ini)} - {fmt_s(fim)})...")
            ok = recortar_par(video_recortado, destino, ini, fim)
            if ok:
                print(f"  Salvo: {Path(destino).name}")

        print("\n  Clipes gerados com sucesso.")
        break

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  RECORTAR ENTREVISTA - PYTHONFAZ MEDIA")
    print("=" * 55)

    validar()

    # Le o input
    dados   = ler_input()
    url     = dados["url"]
    inicio  = dados["inicio"]
    fim     = dados["fim"]

    print(f"\n  URL    : {url}")
    print(f"  Trecho : {inicio} → {fim}\n")

    tmp_dir  = tempfile.gettempdir()
    tmp_full = os.path.join(tmp_dir, "media_yt_full.mp4")

    # Download
    titulo = baixar_video(url, tmp_full)
    nome_base = slug(titulo)

    # Recorte
    mp4_recortado = str(DIR_OUTPUT / f"{nome_base}_trecho.mp4")
    recortar_video(tmp_full, mp4_recortado, inicio, fim)

    # Limpa video completo
    if os.path.exists(tmp_full):
        os.remove(tmp_full)

    # Transcricao
    segmentos = transcrever(mp4_recortado)
    if not segmentos:
        print("  Nenhum segmento transcrito. Verifique o audio.")
        return

    # Extracao de Q&A
    pares = extrair_qa(segmentos)

    # Word
    if pares:
        gerar_word(pares, titulo, inicio, fim)
    else:
        print("  Nenhum par de Q&A identificado pelo Gemini.")

    # Menu de clipes
    if pares:
        menu_clipes(pares, mp4_recortado, nome_base)

    # Abre output
    os.startfile(str(DIR_OUTPUT))

    print("\n" + "=" * 55)
    print("  Pronto!")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
