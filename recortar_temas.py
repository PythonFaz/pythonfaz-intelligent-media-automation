'\n=============================================================\n  RECORTAR POR TEMA - PYTHONFAZ MEDIA\n=============================================================\nLe um MP4 que ja esta em input\\ (sem baixar nada do YouTube) e\num arquivo .txt com temas + trechos (inicio/fim). Para cada\ntema, recorta todos os trechos indicados e junta tudo em UM\nvideo so, deixando um espaco (tela preta + audio mudo) entre\num recorte e outro para voce inserir a transicao depois.\n\nInput esperado em input\\:\n    um unico arquivo .mp4\n    um arquivo chamado exatamente "recortar_temas.txt"   (ver formato abaixo)\n\nFormato do .txt (pode ser tudo em uma linha ou varias linhas,\ntanto faz):\n\n    Tema Tecnologia:\n    inicio: 00:15:07 fim: 00:22:35\n    inicio: 00:25:13 fim: 00:28:10\n\n    Tema Flavio:\n    inicio: 00:10:00 fim: 00:12:00\n\nOutput gerado em output\\:\n    [Tema]_recorte.mp4   (um arquivo por tema)\n    [Tema]_youtube.txt   (sugestoes de titulo + hashtags para colar no YouTube)\n\nDica: se colocar tambem um arquivo *_transcricao.txt em input(gerado pelo transcrever.py), os titulos usam falas reais do\ntrecho como gancho. Sem ele, os titulos saem so com o nome do\ntema.\n\nRequisitos:\n    FFmpeg (e ffprobe) instalado e no PATH\n=============================================================\n'

import os
import re
import subprocess
from pathlib import Path

from validador import validar_ffmpeg, validar_pasta_output, DIR_INPUT, DIR_OUTPUT

DURACAO_TRANSICAO_PADRAO = 1.5  # segundos de "espaco vazio" entre um recorte e outro

# =============================================================
#  HELPERS - TEMPO
# =============================================================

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


def obter_duracao(mp4_path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrapper=1:nokey=1", str(mp4_path)],
        capture_output=True, text=True
    )
    try:
        return float(res.stdout.strip())
    except ValueError:
        return 0.0


def obter_info_video(mp4_path: Path) -> dict:
    """Le largura, altura, fps, sample rate e canais do video original,
    para gerar o espaco de transicao com as mesmas caracteristicas."""
    res_v = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate",
         "-of", "csv=p=0", str(mp4_path)],
        capture_output=True, text=True
    )
    largura, altura, fps = "1920", "1080", "30"
    linha_v = res_v.stdout.strip()
    if linha_v:
        partes = linha_v.split(",")
        if len(partes) >= 3:
            largura, altura, fps = partes[0], partes[1], partes[2]

    res_a = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=sample_rate,channels",
         "-of", "csv=p=0", str(mp4_path)],
        capture_output=True, text=True
    )
    sample_rate, canais = "44100", 2
    linha_a = res_a.stdout.strip()
    if linha_a:
        partes = linha_a.split(",")
        if len(partes) >= 2:
            sample_rate = partes[0]
            try:
                canais = int(partes[1])
            except ValueError:
                canais = 2

    return {
        "largura": largura,
        "altura": altura,
        "fps": fps,
        "sample_rate": sample_rate,
        "layout": "mono" if canais == 1 else "stereo",
    }

# =============================================================
#  HELPERS - ARQUIVOS DE ENTRADA
# =============================================================

def encontrar_mp4() -> Path:
    arquivos = list(DIR_INPUT.glob("*.mp4"))
    if not arquivos:
        print("\n  Erro: nenhum arquivo .mp4 encontrado em input\\.")
        raise SystemExit(1)
    if len(arquivos) > 1:
        print(f"\n  Erro: {len(arquivos)} arquivos .mp4 encontrados em input\\.")
        print("  Deixe apenas 1 video na pasta.")
        for a in arquivos:
            print(f"    - {a.name}")
        raise SystemExit(1)
    return arquivos[0]


NOME_TXT_TEMAS = "recortar_temas.txt"


def encontrar_txt() -> Path:
    caminho = DIR_INPUT / NOME_TXT_TEMAS
    if not caminho.exists():
        print(f"\n  Erro: arquivo {NOME_TXT_TEMAS} não encontrado em input\\.")
        print(f"  Crie um arquivo chamado exatamente '{NOME_TXT_TEMAS}' com os temas no formato:")
        print("    Tema Tecnologia:")
        print("    inicio: 00:15:07 fim: 00:22:35")
        print("    inicio: 00:25:13 fim: 00:28:10")
        raise SystemExit(1)
    return caminho


def ler_temas(txt_path: Path) -> dict:
    """Le o .txt e retorna {nome_do_tema: [(inicio, fim), ...]}.
    Aceita tanto tudo numa linha so quanto varias linhas."""
    texto = txt_path.read_text(encoding="utf-8")

    blocos = re.split(r"Tema\s+([^:\n]+):", texto)
    # blocos[0] = lixo antes do 1o "Tema"; depois alterna nome, conteudo, nome, conteudo...
    temas = {}
    for i in range(1, len(blocos), 2):
        nome = blocos[i].strip()
        conteudo = blocos[i + 1] if i + 1 < len(blocos) else ""
        pares = re.findall(
            r"inicio:\s*([0-9:.,]+)\s*fim:\s*([0-9:.,]+)",
            conteudo,
            flags=re.IGNORECASE,
        )
        pares = [(ini.strip(), fim.strip()) for ini, fim in pares]
        if pares:
            temas[nome] = pares

    if not temas:
        print("\n  Erro: nao encontrei nenhum tema valido no .txt.")
        print("  Formato esperado:")
        print("    Tema Tecnologia:")
        print("    inicio: 00:15:07 fim: 00:22:35")
        raise SystemExit(1)

    return temas


def nome_seguro(texto: str) -> str:
    texto = texto.strip().replace(" ", "_")
    return re.sub(r'[\\/:*?"<>|]', "", texto)

# =============================================================
#  HELPERS - TITULOS E HASHTAGS PARA O YOUTUBE
# =============================================================

HASHTAGS_FIXAS = []


def encontrar_transcricao() -> Path | None:
    """Procura um *_transcricao.txt em input\\ (opcional). Se achar exatamente
    1, usa para gerar ganchos de titulo com falas reais do trecho."""
    arquivos = list(DIR_INPUT.glob("*_transcricao.txt"))
    if len(arquivos) == 1:
        return arquivos[0]
    return None


def parse_transcricao(txt_path: Path) -> list:
    """Le um arquivo no formato '[MM:SS - MM:SS]  texto' (gerado pelo
    transcrever.py) e devolve [(inicio_s, fim_s, texto), ...]."""
    padrao = re.compile(r"\[(\d{1,2}:\d{2}(?::\d{2})?)\s*-\s*(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)")
    linhas = []
    for linha in txt_path.read_text(encoding="utf-8").splitlines():
        m = padrao.match(linha.strip())
        if m:
            ini_s = tempo_para_segundos(m.group(1))
            fim_s = tempo_para_segundos(m.group(2))
            texto = m.group(3).strip()
            if texto:
                linhas.append((ini_s, fim_s, texto))
    return linhas


def extrair_texto_tema(transcricao: list, segmentos_s: list) -> str:
    """Junta as falas da transcricao que caem dentro dos trechos do tema."""
    if not transcricao:
        return ""
    pedacos = []
    for ini_s, fim_s in segmentos_s:
        falas = [t for (li, lf, t) in transcricao if li < fim_s and lf > ini_s]
        if falas:
            pedacos.append(" ".join(falas))
    return " ".join(pedacos).strip()


def escolher_frase_gancho(texto: str, tamanho_max: int = 80) -> str:
    """Escolhe uma frase curta do texto para usar como gancho no titulo."""
    if not texto:
        return ""
    frases = re.split(r"(?<=[.!?])\s+", texto)
    candidatas = [f.strip() for f in frases if 20 <= len(f.strip()) <= tamanho_max]
    if candidatas:
        return candidatas[0].rstrip(".!? ")
    curta = texto.strip()
    return (curta[:tamanho_max].rstrip() + "...") if len(curta) > tamanho_max else curta


def gerar_hashtags(tema: str) -> list:
    tag_tema = "#" + nome_seguro(tema).replace("_", "")
    hashtags = list(HASHTAGS_FIXAS)
    if tag_tema.lower() not in [h.lower() for h in hashtags]:
        hashtags.insert(1, tag_tema)
    return hashtags


def gerar_titulos(tema: str, gancho: str) -> list:
    titulos = []
    if gancho:
        titulos.append(f'Destaque: "{gancho}"')
    titulos.append(f"Entenda {tema}")
    titulos.append(f"{tema} — o que foi explicado no vídeo completo")
    return titulos


def montar_arquivo_youtube(tema: str, segmentos_s: list, transcricao: list) -> Path:
    texto = extrair_texto_tema(transcricao, segmentos_s)
    gancho = escolher_frase_gancho(texto)
    titulos = gerar_titulos(tema, gancho)
    hashtags = gerar_hashtags(tema)

    linhas = [
        f"Sugestoes de titulo - {tema}",
        "-" * 40,
    ]
    for i, t in enumerate(titulos, 1):
        linhas.append(f"{i}. {t}")
    linhas.append("")
    linhas.append("Hashtags:")
    linhas.append(" ".join(hashtags))
    if not texto:
        linhas.append("")
        linhas.append("(obs: nao encontrei *_transcricao.txt em input\\, titulos gerados so pelo nome do tema)")

    saida = DIR_OUTPUT / f"{nome_seguro(tema)}_youtube.txt"
    saida.write_text("\n".join(linhas), encoding="utf-8")
    return saida

# =============================================================
#  VALIDACAO
# =============================================================

def validar_segmentos(mp4_path: Path, duracao_total: float, tema: str, segmentos: list) -> list:
    """Valida cada par inicio/fim e devolve a lista em segundos [(ini_s, fim_s), ...]."""
    validados = []
    for inicio, fim in segmentos:
        ini_s = tempo_para_segundos(inicio)
        fim_s = tempo_para_segundos(fim)

        if duracao_total and ini_s >= duracao_total:
            print(f"\n  Erro [{tema}]: inicio ({inicio}) e maior que a duracao do video ({fmt_tempo(duracao_total)}).")
            raise SystemExit(1)
        if fim_s <= ini_s:
            print(f"\n  Erro [{tema}]: fim ({fim}) precisa ser maior que inicio ({inicio}).")
            raise SystemExit(1)
        if duracao_total and fim_s > duracao_total:
            print(f"\n  Erro [{tema}]: fim ({fim}) e maior que a duracao do video ({fmt_tempo(duracao_total)}).")
            raise SystemExit(1)

        validados.append((ini_s, fim_s))
    return validados

# =============================================================
#  MONTAGEM DO VIDEO POR TEMA
# =============================================================

def montar_video_tema(mp4_path: Path, tema: str, segmentos_s: list, info: dict, duracao_transicao: float) -> Path:
    comando = ["ffmpeg", "-y"]
    pares_filtro = []  # lista de (label_video, label_audio)
    idx = 0

    for i, (ini_s, fim_s) in enumerate(segmentos_s):
        dur = fim_s - ini_s
        comando += ["-ss", str(ini_s), "-t", str(dur), "-i", str(mp4_path)]
        pares_filtro.append((f"{idx}:v:0", f"{idx}:a:0"))
        idx += 1

        e_ultimo = (i == len(segmentos_s) - 1)
        if not e_ultimo and duracao_transicao > 0:
            comando += [
                "-f", "lavfi", "-t", str(duracao_transicao),
                "-i", f"color=c=black:s={info['largura']}x{info['altura']}:r={info['fps']}",
            ]
            idx_video_transicao = idx
            idx += 1

            comando += [
                "-f", "lavfi", "-t", str(duracao_transicao),
                "-i", f"anullsrc=channel_layout={info['layout']}:sample_rate={info['sample_rate']}",
            ]
            idx_audio_transicao = idx
            idx += 1

            pares_filtro.append((f"{idx_video_transicao}:v:0", f"{idx_audio_transicao}:a:0"))

    partes_filtro = "".join(f"[{v}][{a}]" for v, a in pares_filtro)
    filtro_complexo = f"{partes_filtro}concat=n={len(pares_filtro)}:v=1:a=1[outv][outa]"

    saida = DIR_OUTPUT / f"{nome_seguro(tema)}_recorte.mp4"

    comando += [
        "-filter_complex", filtro_complexo,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-c:a", "aac",
        "-preset", "fast", "-crf", "18",
        str(saida)
    ]

    print(f"\n  Montando tema '{tema}' ({len(segmentos_s)} trecho(s))...")
    res = subprocess.run(comando, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"\n  Erro no FFmpeg [{tema}]:\n{res.stderr[-1500:]}")
        raise SystemExit(1)

    print(f"  Salvo: {saida.name}")
    return saida

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  RECORTAR POR TEMA - PYTHONFAZ MEDIA")
    print("=" * 55)

    print("\n  Validando ambiente...\n")
    validar_ffmpeg()
    validar_pasta_output()

    mp4_path = encontrar_mp4()
    txt_path = encontrar_txt()
    print(f"  Video encontrado: {mp4_path.name}")
    print(f"  Lista de temas  : {txt_path.name}")

    duracao_total = obter_duracao(mp4_path)
    if duracao_total:
        print(f"  Duracao total do video: {fmt_tempo(duracao_total)}")

    info = obter_info_video(mp4_path)
    temas = ler_temas(txt_path)

    transcricao_path = encontrar_transcricao()
    transcricao = parse_transcricao(transcricao_path) if transcricao_path else []
    if transcricao_path:
        print(f"  Transcricao encontrada: {transcricao_path.name} (usada para sugerir titulos)")
    else:
        print("  Nenhuma *_transcricao.txt em input\\ — titulos serao gerados so pelo nome do tema")

    print(f"\n  {len(temas)} tema(s) encontrado(s):")
    for tema, segmentos in temas.items():
        print(f"    - {tema}: {len(segmentos)} trecho(s)")

    entrada = input(
        f"\n  Duracao do espaco de transicao entre trechos, em segundos"
        f" (Enter = {DURACAO_TRANSICAO_PADRAO}s): "
    ).strip()
    try:
        duracao_transicao = float(entrada.replace(",", ".")) if entrada else DURACAO_TRANSICAO_PADRAO
    except ValueError:
        duracao_transicao = DURACAO_TRANSICAO_PADRAO

    # Valida tudo antes de comecar a processar
    temas_validados = {}
    for tema, segmentos in temas.items():
        temas_validados[tema] = validar_segmentos(mp4_path, duracao_total, tema, segmentos)

    print(f"\n  Resumo:")
    print(f"    Video           : {mp4_path.name}")
    print(f"    Temas           : {len(temas_validados)}")
    print(f"    Espaco transicao: {duracao_transicao}s entre trechos do mesmo tema")

    confirma = input("\n  Confirmar? (Enter = sim / N = cancelar): ").strip().upper()
    if confirma == "N":
        print("  Cancelado.")
        return

    saidas = []
    for tema, segmentos_s in temas_validados.items():
        saida = montar_video_tema(mp4_path, tema, segmentos_s, info, duracao_transicao)
        saidas.append(saida)
        saida_youtube = montar_arquivo_youtube(tema, segmentos_s, transcricao)
        saidas.append(saida_youtube)

    os.startfile(str(DIR_OUTPUT))

    print("\n" + "=" * 55)
    print("  Pronto!")
    for s in saidas:
        print(f"  {s.name}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
