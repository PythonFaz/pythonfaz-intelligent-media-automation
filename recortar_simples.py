"\n=============================================================\n  RECORTAR SIMPLES - PYTHONFAZ MEDIA\n=============================================================\nBaixa um video do YouTube, recorta o trecho definido,\ntranscreve com Whisper e salva tudo em output\\ pronto\npara edicao manual. Sem menus, sem Gemini, sem Word.\n\nInput esperado em input\\:\n    recortar.txt com o seguinte formato:\n    ─────────────────────────────────────\n    url: https://www.youtube.com/watch?v=XXXX\n    inicio: 02:30\n    fim: 05:45\n    ─────────────────────────────────────\n\n    O campo 'fim' e opcional. Se voce quiser recortar do\n    'inicio' ate o final do video, apenas deixe a linha em\n    branco ou remova ela do arquivo:\n    ─────────────────────────────────────\n    url: https://www.youtube.com/watch?v=XXXX\n    inicio: 02:30\n    fim:\n    ─────────────────────────────────────\n\nOutput gerado em output\\:\n    [titulo]_trecho.mp4        recorte do video\n    [titulo]_transcricao.txt   transcricao com timestamps\n\nRequisitos:\n    pip install yt-dlp openai-whisper\n    FFmpeg instalado e no PATH\n=============================================================\n"

import os
import subprocess
import tempfile
from pathlib import Path

from validador import (
    validar_ffmpeg, validar_modulos, validar_pasta_output,
    validar_arquivo_input, DIR_INPUT, DIR_OUTPUT,
)

# =============================================================
#  CONFIG
# =============================================================

WHISPER_MODEL      = "small"
ARQUIVO_INPUT      = "recortar.txt"
MOSTRAR_TIMESTAMPS = True   # True = inclui [MM:SS] em cada linha

# Cookies para o YouTube (evita erro "Sign in to confirm you're not a bot").
#
# Opcao 1 (RECOMENDADA / mais confiavel no Windows) - arquivo cookies.txt
#   exportado manualmente:
#   1. Instale a extensao "Get cookies.txt LOCALLY" no Chrome/Edge/Firefox.
#   2. Va ate youtube.com logado na sua conta.
#   3. Clique na extensao e exporte os cookies do site youtube.com.
#   4. Salve o arquivo (ex: cookies.txt) e informe o caminho abaixo.
COOKIES_FILE = os.getenv("MEDIA_COOKIES_FILE") or None  # <-- AJUSTE se salvou em outro lugar

# Opcao 2 - usar cookies direto do navegador. No Windows costuma falhar com
#   "Could not copy Chrome cookie database" mesmo com o navegador fechado,
#   porque processos em segundo plano mantem o arquivo travado. So funciona
#   de forma confiavel se COOKIES_FILE estiver vazio. Se preencher COOKIES_FILE
#   acima, esta opcao e ignorada.
#   Valores aceitos: "chrome", "firefox", "edge", "brave", "opera", "vivaldi", "safari"
#   Para nao usar, deixe como None.
COOKIES_FROM_BROWSER = None

# =============================================================
#  HELPERS
# =============================================================

def validar():
    print("\n  Validando ambiente...\n")
    validar_arquivo_input(ARQUIVO_INPUT)
    validar_ffmpeg()
    validar_modulos(["yt_dlp", "whisper"])
    validar_pasta_output()
    print()


def ler_input() -> dict:
    caminho = DIR_INPUT / ARQUIVO_INPUT
    dados = {}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha.startswith("url:"):
            dados["url"] = linha.replace("url:", "").strip()
        elif linha.startswith("inicio:"):
            dados["inicio"] = linha.replace("inicio:", "").strip()
        elif linha.startswith("fim:"):
            dados["fim"] = linha.replace("fim:", "").strip()

    erros = []
    if not dados.get("url"):    erros.append("'url' nao encontrada")
    if not dados.get("inicio"): erros.append("'inicio' nao encontrado")
    # 'fim' e opcional: se nao informado, recorta ate o final do video

    if erros:
        print(f"\n  Erro no recortar.txt: {', '.join(erros)}")
        print("  Formato esperado:")
        print("    url: https://www.youtube.com/watch?v=XXXX")
        print("    inicio: 02:30")
        print("    fim: 05:45   (opcional - deixe em branco para ir ate o final)\n")
        raise SystemExit(1)

    return dados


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


# def slug(texto: str) -> str:
#     import re
#     s = re.sub(r"[^\w\s-]", "", texto.lower())
#     s = re.sub(r"[\s_-]+", "_", s)
#     return s[:50].strip("_")

def slug(texto: str) -> str:
    import re
    import unicodedata
    # Remove acentos antes de qualquer coisa
    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(c for c in texto if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^\w\s-]", "", texto.lower())
    s = re.sub(r"[\s_-]+", "_", s)
    return s[:50].strip("_")

# =============================================================
#  DOWNLOAD E RECORTE
# =============================================================

def baixar_e_recortar(url: str, inicio: str, fim: str | None) -> tuple[str, str]:
    "Baixa o video completo, recorta e salva em output\\. Retorna (titulo, caminho_mp4).\n\n    Se 'fim' for None/vazio, recorta do 'inicio' ate o final do video.\n    "
    import yt_dlp

    tmp_full = os.path.join(tempfile.gettempdir(), "media_simples_full.mp4")

    print(f"  Baixando video...")
    opcoes_base = {
        "merge_output_format": "mp4",
        "outtmpl":             tmp_full,
        "quiet":               True,
        "no_warnings":         True,
        # Permite que o yt-dlp baixe o resolvedor de JS challenge (EJS) do
        # GitHub quando o YouTube exigir. Sem isso, apenas formatos de
        # imagem (storyboard) ficam disponíveis. Requer um runtime JS
        # instalado (ex: Deno) e acesso a github.com / githubusercontent.com.
        "remote_components":   (["ejs:github"] if os.getenv("MEDIA_ALLOW_REMOTE_COMPONENTS") == "1" else []),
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
        {"format": "bv*+ba/b"},
        {"format": "best"},
        {"format": "18"},
        {"format": "best", "extractor_args": {"youtube": {"player_client": ["ios"]}}},
    ]

    titulo = None
    ultimo_erro = None
    for i, extra in enumerate(tentativas, start=1):
        opcoes = {**opcoes_base, **extra}
        try:
            with yt_dlp.YoutubeDL(opcoes) as ydl:
                info  = ydl.extract_info(url, download=True)
                titulo = info.get("title", "video")
            break
        except yt_dlp.utils.DownloadError as e:
            msg = str(e)
            ultimo_erro = e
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

    # Recorte
    nome_base  = slug(titulo)
    mp4_saida  = str(DIR_OUTPUT / f"{nome_base}_trecho.mp4")

    comando = [
        "ffmpeg", "-y",
        "-ss", str(tempo_para_segundos(inicio)),
        "-i", tmp_full,
    ]

    if fim:
        dur_s = tempo_para_segundos(fim) - tempo_para_segundos(inicio)
        print(f"  Recortando {inicio} -> {fim} ({dur_s:.0f}s)...")
        comando += ["-t", str(dur_s)]
    else:
        print(f"  Recortando {inicio} -> final do video...")

    comando += [
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        mp4_saida
    ]

    res = subprocess.run(comando, capture_output=True, text=True)

    # Remove video completo
    if os.path.exists(tmp_full):
        os.remove(tmp_full)

    if res.returncode != 0:
        print(f"  Erro no FFmpeg:\n{res.stderr[-1000:]}")
        raise SystemExit(1)

    print(f"  Salvo: {Path(mp4_saida).name}")
    return titulo, mp4_saida, nome_base

# =============================================================
#  TRANSCRICAO
# =============================================================

def transcrever(mp4_path: str, nome_base: str, offset: float = 0.0) -> str:
    'Transcreve o audio e salva .txt em output\\. Retorna caminho do .txt.'
    import whisper

    print(f"  Transcrevendo com Whisper ({WHISPER_MODEL})...")

    import tempfile as _tmp
    audio_temp = os.path.join(_tmp.gettempdir(), "media_simples_audio.wav")
    subprocess.run([
        "ffmpeg", "-y", "-i", mp4_path,
        "-vn", "-ac", "1", "-ar", "16000",
        "-acodec", "pcm_s16le", audio_temp
    ], capture_output=True)

    model   = whisper.load_model(WHISPER_MODEL)
    resultado = model.transcribe(audio_temp, language="pt", verbose=False)

    if os.path.exists(audio_temp):
        os.remove(audio_temp)

    # Monta texto
    linhas = []
    for seg in resultado["segments"]:
        texto = seg["text"].strip()
        if not texto:
            continue
        if MOSTRAR_TIMESTAMPS:
            ts_ini = fmt_tempo(seg["start"] + offset)
            ts_fim = fmt_tempo(seg["end"]   + offset)
            linhas.append(f"[{ts_ini} - {ts_fim}]  {texto}")
        else:
            linhas.append(texto)

    conteudo   = "\n".join(linhas)
    txt_saida  = str(DIR_OUTPUT / f"{nome_base}_transcricao.txt")
    Path(txt_saida).write_text(conteudo, encoding="utf-8")

    print(f"  {len(linhas)} segmentos transcritos")
    print(f"  Salvo: {Path(txt_saida).name}")
    return txt_saida

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  RECORTAR SIMPLES - PYTHONFAZ MEDIA")
    print("=" * 55)

    validar()

    dados  = ler_input()
    url    = dados["url"]
    inicio = dados["inicio"]
    fim    = dados.get("fim") or None
    offset = tempo_para_segundos(inicio)

    print(f"\n  URL    : {url}")
    print(f"  Trecho : {inicio} -> {fim if fim else 'final do video'}\n")

    # Download + recorte
    titulo, mp4_path, nome_base = baixar_e_recortar(url, inicio, fim)

    # Transcrição (timestamps ajustados pelo offset do trecho)
    txt_path = transcrever(mp4_path, nome_base, offset=offset)

    # Abre output
    os.startfile(str(DIR_OUTPUT))

    print("\n" + "=" * 55)
    print("  Pronto!")
    print(f"  {Path(mp4_path).name}")
    print(f"  {Path(txt_path).name}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
