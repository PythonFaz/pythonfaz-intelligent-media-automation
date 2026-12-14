'\n=============================================================\n  PIPELINE COMPLETO — PYTHONFAZ MEDIA\n=============================================================\nFluxo completo automatizado com pausas para revisão:\n\n  1. Lê input\\input.docx\n  2. Gemini gera nome, título, descrição e tags\n  3. Revisão e confirmação do nome\n  4. Gera .mp3 via ElevenLabs\n  5. Pausa para ouvir e aprovar o áudio\n  6. Transcreve com Whisper e monta vídeo 9:16 com legendas\n  7. Salva metadados YouTube para revisão\n  8. Pausa para revisar vídeo, título e descrição\n  9. Upload para YouTube (privado)\n\nInput esperado em input\\:\n    input.docx         ← texto a narrar\n    1.png / 2.png ...  ← imagens de apoio (opcional, até 3)\n    apresentador.png          ← imagem do apresentador (abertura/encerramento)\n\nOutput gerado em output\\:\n    [nome].mp3\n    [nome].mp4\n    [nome].ass\n    [nome]_youtube.txt\n=============================================================\n'

import os
import re
import sys
import shutil
import subprocess
import tempfile
from pathlib import Path

from validador import (
    validar_para_pipeline_completo,
    get_key, DIR_INPUT, DIR_OUTPUT, DIR_CONFIG, FONT_PRINCIPAL,
)

# =============================================================
#  CONFIG DE CONTEÚDO
# =============================================================

FALA_OLA       = "Olá pessoal, bem-vindos!"
FALA_DESPEDIDA = "Obrigado por acompanhar."
AUDIO_SPEED    = 1.1

RODAPE = ("✅ INSCREVA-SE NO CANAL:\n"
          "\n"
          "\n"
          "")

# =============================================================
#  CONFIG DE VÍDEO
# =============================================================

VIDEO_W = 1080
VIDEO_H = 1920

PALAVRAS_POR_GRUPO      = 3
WHISPER_MODEL           = "small"
FONT_PATH               = str(FONT_PRINCIPAL)
FONT_SIZE               = 80
LEGENDA_Y_RATIO         = 0.78
CONTORNO                = 4
COR_PALAVRA_ATIVA       = "&H00FFFF&"
COR_PALAVRA_NORMAL      = "&HFFFFFF&"
COR_CONTORNO            = "&H00000000&"
COR_SOMBRA              = "&HC0000000&"
SEG_APRESENTADOR_ABERTURA      = 4
SEG_APRESENTADOR_ENCERRAMENTO  = 4

# Layout da imagem de apoio no vídeo 9:16. Opções:
#   "A" — Centralizada, preserva proporção original (fundo blur preenche o resto)
#   "B" — Imagem na parte inferior (60% da tela), fundo blur em cima
#   "C" — Imagem maior (~70% da tela), posicionada mais acima
IMAGE_LAYOUT = "A"  # ← altere aqui

# =============================================================
#  CONFIG YOUTUBE
# =============================================================

TOKEN_FILE     = str(DIR_CONFIG / "token_upload.json")
CLIENT_SECRETS = str(DIR_CONFIG / "client_secrets.json")
PRIVACIDADE    = "private"
PARA_CRIANCAS  = False
CATEGORY_ID    = os.getenv("MEDIA_CATEGORY_ID", "27")

SCOPES_YT = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]

# =============================================================
#  HELPERS
# =============================================================

def sep(titulo=""):
    print("\n" + "=" * 55)
    if titulo:
        print(f"  {titulo}")
        print("=" * 55)


def pausar(msg: str):
    print(f"\n  ⏸️  {msg}")
    while True:
        r = input("  Continuar? (s = sim / n = abortar): ").strip().lower()
        if r == "s": return
        if r == "n":
            print("\n  ❌ Pipeline abortado.\n")
            sys.exit(0)
        print("  ⚠️  Digite s ou n.")


# =============================================================
#  ETAPA 1 — LER DOCX
# =============================================================

def ler_docx() -> str:
    from docx import Document
    caminho = DIR_INPUT / "input.docx"
    doc = Document(str(caminho))
    linhas = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    texto = "\n".join(linhas)
    print(f"  ✅ {len(texto)} caracteres lidos")
    return texto


# =============================================================
#  ETAPA 2 — GEMINI: METADADOS
# =============================================================

def get_gemini():
    from google import genai
    return genai.Client(api_key=get_key("gemini", "api_key"))


def gemini(prompt: str) -> str:
    client = get_gemini()
    return client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text.strip()


def gerar_metadados(texto: str) -> dict:
    print("  🤖 Gerando metadados com Gemini...")
    resposta = gemini(f"""
Você é especialista em SEO para YouTube para conteúdo audiovisual.
Com base no texto abaixo, gere:

1. NOME: nome de arquivo curto. Apenas letras minúsculas, números e underscores. Máximo 40 chars.
2. TÍTULO: máximo 60 chars, direto e impactante. Sem aspas.
3. RESUMO: descrição de 3-4 linhas, linguagem jovem. Sem hashtags.
4. HASHTAGS: 8 hashtags relevantes. Use termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...
5. TAGS: 10 tags para o YouTube separadas por vírgula (sem #).

Retorne APENAS neste formato exato:
NOME: ...
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...
TAGS: ...

Texto:
{texto[:500]}
""")

    meta = {"nome": "apresentador_video", "titulo": "", "resumo": "", "hashtags": "", "tags": []}
    for linha in resposta.splitlines():
        if linha.startswith("NOME:"):
            n = re.sub(r"[^a-z0-9_]", "_", linha.replace("NOME:", "").strip().lower())
            meta["nome"] = re.sub(r"_+", "_", n).strip("_")[:40] or "apresentador_video"
        elif linha.startswith("TÍTULO:"):   meta["titulo"]   = linha.replace("TÍTULO:", "").strip()
        elif linha.startswith("RESUMO:"):   meta["resumo"]   = linha.replace("RESUMO:", "").strip()
        elif linha.startswith("HASHTAGS:"): meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()
        elif linha.startswith("TAGS:"):
            meta["tags"] = [t.strip().lower() for t in linha.replace("TAGS:", "").split(",") if t.strip()]

    print(f"  ✅ Nome   : {meta['nome']}")
    print(f"  ✅ Título : {meta['titulo']}")
    return meta


def revisar_nome(nome: str) -> str:
    print(f"\n  Nome sugerido: {nome}")
    novo = input("  Enter para aceitar ou digite outro: ").strip()
    if not novo:
        return nome
    novo = re.sub(r"[^a-z0-9_]", "_", novo.lower())
    return re.sub(r"_+", "_", novo).strip("_")[:40]


# =============================================================
#  ETAPA 3 — GERAR ÁUDIO
# =============================================================

def gerar_audio(texto_completo: str, caminho: str):
    from elevenlabs.client import ElevenLabs
    print(f"  🎙️  Gerando áudio...")
    client = ElevenLabs(api_key=get_key("elevenlabs", "api_key"))
    audio = client.text_to_speech.convert(
        voice_id=get_key("elevenlabs", "voice_id"),
        text=texto_completo,
        model_id="eleven_multilingual_v2",
        output_format="mp3_44100_128",
        voice_settings={
            "speed": AUDIO_SPEED, "stability": 0.45,
            "similarity_boost": 0.75, "style": 0.3,
        }
    )
    with open(caminho, "wb") as f:
        for chunk in audio:
            f.write(chunk)
    print(f"  ✅ Áudio salvo: {Path(caminho).name}")


# =============================================================
#  ETAPA 4 — LEGENDAS (Whisper + ASS)
# =============================================================

def transcrever(audio_path: str) -> list[dict]:
    import whisper
    print("  🔍 Transcrevendo com Whisper...")
    model = whisper.load_model(WHISPER_MODEL)
    r = model.transcribe(audio_path, language="pt", word_timestamps=True)
    palavras = []
    for seg in r["segments"]:
        if "words" in seg:
            for w in seg["words"]:
                palavras.append({"word": w["word"].strip(), "start": w["start"], "end": w["end"]})
    print(f"  ✅ {len(palavras)} palavras")
    return palavras


def agrupar(palavras):
    grupos = []
    for i in range(0, len(palavras), PALAVRAS_POR_GRUPO):
        b = palavras[i:i+PALAVRAS_POR_GRUPO]
        grupos.append({"words": b, "start": b[0]["start"], "end": b[-1]["end"]})
    return grupos


def t_ass(s):
    h=int(s//3600); m=int((s%3600)//60); sc=int(s%60); cs=int((s%1)*100)
    return f"{h}:{m:02d}:{sc:02d}.{cs:02d}"


def gerar_ass(palavras, grupos) -> str:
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
    for g in grupos:
        for idx_a, pa in enumerate(g["words"]):
            partes = []
            for idx, w in enumerate(g["words"]):
                if idx == idx_a:
                    partes.append(f"{{\\c{COR_PALAVRA_ATIVA}\\b1}}{w['word']}{{\\c{COR_PALAVRA_NORMAL}\\b0}}")
                else:
                    partes.append(w["word"])
            linhas.append(f"Dialogue: 0,{t_ass(pa['start'])},{t_ass(pa['end'])},Default,,0,0,0,,{' '.join(partes)}")
    return cab + "\n".join(linhas)


# =============================================================
#  ETAPA 5 — MONTAR VÍDEO
# =============================================================

def obter_duracao(path: str) -> float:
    r = subprocess.run([
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", path
    ], capture_output=True, text=True)
    return float(r.stdout.strip())


def encontrar_imagens() -> tuple[str | None, list[str]]:
    """Retorna (apresentador_img, [imagens_apoio])."""
    apresentador = None
    for nome in ["apresentador.png", "apresentador.jpg", "2.png", "2.jpg"]:
        if (DIR_INPUT / nome).exists():
            apresentador = str(DIR_INPUT / nome)
            break

    apoio = []
    for i in range(1, 4):
        for ext in ["png", "jpg", "jpeg"]:
            p = DIR_INPUT / f"{i}.{ext}"
            if p.exists() and str(p) != apresentador:
                apoio.append(str(p))
                break

    if apresentador:
        print(f"  ✅ Imagem do apresentador: {Path(apresentador).name}")
    else:
        print("  ⚠️  Imagem do apresentador não encontrada em input\\ — vídeo preto no lugar")
    if apoio:
        print(f"  ✅ {len(apoio)} imagem(ns) de apoio: {', '.join(Path(p).name for p in apoio)}")
    else:
        print("  ℹ️  Nenhuma imagem de apoio — usando só o apresentador")
    return apresentador, apoio


def montar_video(mp3_path: str, ass_path: str, output_path: str, layout: str = "A"):
    print("  🎬 Montando vídeo 9:16 com legendas...")

    apresentador_img, imagens_apoio = encontrar_imagens()
    duracao = obter_duracao(mp3_path)

    # Monta segmentos
    PLACEHOLDER = apresentador_img  # pode ser None
    segs = []

    # Abertura
    segs.append({"img": PLACEHOLDER, "dur": float(SEG_APRESENTADOR_ABERTURA)})

    if imagens_apoio:
        tempo_meio = duracao - SEG_APRESENTADOR_ABERTURA - SEG_APRESENTADOR_ENCERRAMENTO
        if tempo_meio > 0:
            dur_por_img = tempo_meio / len(imagens_apoio)
            for img in imagens_apoio:
                segs.append({"img": img, "dur": round(dur_por_img, 3)})

    # Encerramento
    segs.append({"img": PLACEHOLDER, "dur": float(SEG_APRESENTADOR_ENCERRAMENTO)})

    # Monta comando FFmpeg
    ass_temp = os.path.join(tempfile.gettempdir(), "media_pipeline_temp.ass")
    shutil.copy(ass_path, ass_temp)
    ass_esc = ass_temp.replace("\\", "/").replace(":", "\\:")

    cmd = ["ffmpeg", "-y"]

    for seg in segs:
        if seg["img"]:
            cmd += ["-loop", "1", "-t", str(seg["dur"]), "-i", seg["img"]]
        else:
            # Vídeo preto se não tiver imagem
            cmd += ["-f", "lavfi", "-t", str(seg["dur"]),
                    "-i", f"color=c=black:s={VIDEO_W}x{VIDEO_H}:r=30"]

    cmd += ["-i", mp3_path]
    idx_audio = len(segs)

    filter_parts = []
    for i, seg in enumerate(segs):
        is_apresentador = (seg["img"] == apresentador_img)

        if is_apresentador:
            # Imagem do apresentador: filtro padrão de referência (zoom com crop) — já funciona bem
            filter_parts.append(
                f"[{i}:v]split[bg{i}][fg{i}];"
                f"[bg{i}]scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,boxblur=20:20[blur{i}];"
                f"[fg{i}]scale={VIDEO_W}:-2:flags=lanczos,"
                f"crop={VIDEO_W}:min(ih\\,{VIDEO_H}):0:(ih-min(ih\\,{VIDEO_H}))/2[fg_scaled{i}];"
                f"[blur{i}][fg_scaled{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30[v{i}]"
            )
        elif layout == "A":
            # Opção A (imagem de apoio): preserva proporção com pad — sem deformação
            filter_parts.append(
                f"[{i}:v]split[bg{i}][fg{i}];"
                f"[bg{i}]scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,boxblur=20:20[blur{i}];"
                f"[fg{i}]scale={VIDEO_W}:-2:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={VIDEO_W}:{VIDEO_H}:(ow-iw)/2:(oh-ih)/2:black@0[fg_scaled{i}];"
                f"[blur{i}][fg_scaled{i}]overlay=(W-w)/2:(H-h)/2,setsar=1,fps=30[v{i}]"
            )
        elif layout == "B":
            # Opção B (imagem de apoio): parte inferior (~60% da altura), sem deformação
            img_h = int(VIDEO_H * 0.60)
            filter_parts.append(
                f"[{i}:v]split[bg{i}][fg{i}];"
                f"[bg{i}]scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,boxblur=20:20[blur{i}];"
                f"[fg{i}]scale={VIDEO_W}:{img_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={VIDEO_W}:{img_h}:(ow-iw)/2:(oh-ih)/2:black@0,setsar=1[fg_scaled{i}];"
                f"[blur{i}][fg_scaled{i}]overlay=(W-w)/2:H-h,setsar=1,fps=30[v{i}]"
            )
        else:
            # Opção C (imagem de apoio): zoom moderado (~70% da tela), sem deformação
            img_h = int(VIDEO_H * 0.70)
            offset_y = int(VIDEO_H * 0.15)
            filter_parts.append(
                f"[{i}:v]split[bg{i}][fg{i}];"
                f"[bg{i}]scale={VIDEO_W}:{VIDEO_H}:flags=lanczos,boxblur=20:20[blur{i}];"
                f"[fg{i}]scale={VIDEO_W}:{img_h}:force_original_aspect_ratio=decrease:flags=lanczos,"
                f"pad={VIDEO_W}:{img_h}:(ow-iw)/2:(oh-ih)/2:black@0[fg_scaled{i}];"
                f"[blur{i}][fg_scaled{i}]overlay=(W-w)/2:{offset_y},setsar=1,fps=30[v{i}]"
            )

    concat_in = "".join(f"[v{i}]" for i in range(len(segs)))
    filter_parts.append(f"{concat_in}concat=n={len(segs)}:v=1:a=0[base]")
    filter_parts.append(f"[base]ass='{ass_esc}'[vfinal]")

    cmd += [
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vfinal]", "-map", f"{idx_audio}:a",
        "-c:v", "libx264", "-c:a", "aac",
        "-shortest", "-preset", "slow", "-crf", "15",
        output_path
    ]

    res = subprocess.run(cmd, capture_output=True, text=True)
    if os.path.exists(ass_temp):
        os.remove(ass_temp)

    if res.returncode != 0:
        print("  ❌ Erro no FFmpeg:")
        print(res.stderr[-2000:])
        return False

    print(f"  ✅ Vídeo salvo: {Path(output_path).name}")
    return True


# =============================================================
#  ETAPA 6 — SALVAR METADADOS
# =============================================================

def salvar_metadados(meta: dict, nome: str):
    descricao_completa = f"{meta['resumo']}\n\n{RODAPE}\n\n{meta['hashtags']}"
    conteudo = "\n".join([
        "=" * 55, "  METADADOS PARA O YOUTUBE", "=" * 55, "",
        "📌 TÍTULO SUGERIDO:", f"   {meta['titulo']}", "",
        "📄 DESCRIÇÃO:", f"   {meta['resumo']}", "", RODAPE, "",
        "🏷️  HASHTAGS:", f"   {meta['hashtags']}", "", "=" * 55,
    ])
    caminho = DIR_OUTPUT / f"{nome}_youtube.txt"
    caminho.write_text(conteudo, encoding="utf-8")
    print(f"  ✅ Metadados: {caminho.name}")
    return descricao_completa


# =============================================================
#  ETAPA 7 — UPLOAD
# =============================================================

def get_youtube():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = None
    if Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES_YT)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES_YT)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print("  ✅ Token salvo")
    return build("youtube", "v3", credentials=creds)


def fazer_upload(youtube, mp4_path, titulo, descricao, tags, playlist_id) -> str:
    from googleapiclient.http import MediaFileUpload
    print(f"  📤 Iniciando upload...")
    body = {
        "snippet": {"title": titulo, "description": descricao,
                    "tags": tags, "categoryId": CATEGORY_ID},
        "status":  {"privacyStatus": PRIVACIDADE, "selfDeclaredMadeForKids": PARA_CRIANCAS}
    }
    media = MediaFileUpload(mp4_path, mimetype="video/mp4",
                            resumable=True, chunksize=1024*1024*5)
    from portfolio_tools import confirmar_upload
    confirmar_upload()
    req = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            print(f"  ⏳ Enviando... {int(status.progress()*100)}%", end="\r")
    video_id = response["id"]
    print(f"\n  ✅ Upload concluído! → https://www.youtube.com/watch?v={video_id}")

    if playlist_id:
        youtube.playlistItems().insert(
            part="snippet",
            body={"snippet": {"playlistId": playlist_id,
                              "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
        ).execute()
        print("  ✅ Adicionado à playlist")

    return video_id


# =============================================================
#  PIPELINE PRINCIPAL
# =============================================================

def main():
    sep("PIPELINE COMPLETO — PYTHONFAZ MEDIA")
    validar_para_pipeline_completo()

    # ── 1. Ler texto ─────────────────────────────────────────
    sep("ETAPA 1 — Lendo input.docx")
    texto = ler_docx()
    texto_completo = f"{FALA_OLA}\n{texto}\n{FALA_DESPEDIDA}"

    # ── 2. Metadados ─────────────────────────────────────────
    sep("ETAPA 2 — Gerando metadados")
    meta = gerar_metadados(texto)
    nome = revisar_nome(meta["nome"])

    mp3_path = str(DIR_OUTPUT / f"{nome}.mp3")
    mp4_path = str(DIR_OUTPUT / f"{nome}.mp4")
    ass_path = str(DIR_OUTPUT / f"{nome}.ass")

    # ── 3. Gerar áudio ───────────────────────────────────────
    sep("ETAPA 3 — Gerando áudio")
    mp3_existente = next(iter(sorted(DIR_INPUT.glob("*.mp3"))), None)
    if mp3_existente:
        print(f"  ♻️  MP3 encontrado em input: {mp3_existente.name} — pulando geração")
        shutil.copy(str(mp3_existente), mp3_path)
        print(f"  ✅ Áudio copiado para: {Path(mp3_path).name}")
    else:
        gerar_audio(texto_completo, mp3_path)
    os.startfile(mp3_path)
    pausar("Ouça o áudio. O resultado ficou bom?")

    # ── 4. Transcrição e legendas ────────────────────────────
    sep("ETAPA 4 — Gerando legendas")
    palavras = transcrever(mp3_path)
    grupos   = agrupar(palavras)
    print(f"  ✅ {len(grupos)} grupos de legendas")
    Path(ass_path).write_text(gerar_ass(palavras, grupos), encoding="utf-8")
    print("  ✅ Arquivo .ass gerado")

    # ── 5. Montar vídeo ──────────────────────────────────────
    sep("ETAPA 5 — Montando vídeo 9:16")
    print("  Layout das imagens de apoio (1.png, 2.png, 3.png):")
    print("  [A] Centralizada — preserva proporção, fundo blur preenche o resto")
    print("  [B] Imagem na parte inferior (60% da tela), fundo blur em cima")
    print("  [C] Imagem maior (~70% da tela), posicionada mais acima")
    while True:
        layout = input("  Escolha o layout (A/B/C) [padrão: A]: ").strip().upper()
        if layout in ("", "A", "B", "C"):
            IMAGE_LAYOUT = layout or "A"
            print(f"  ✅ Layout selecionado: {IMAGE_LAYOUT}")
            break
        print("  ⚠️  Digite A, B ou C.")
    ok = montar_video(mp3_path, ass_path, mp4_path, IMAGE_LAYOUT)
    if not ok:
        print("  ❌ Falha na geração do vídeo. Pipeline abortado.")
        sys.exit(1)

    # ── 6. Metadados para revisão ────────────────────────────
    sep("ETAPA 6 — Salvando metadados")
    descricao_completa = salvar_metadados(meta, nome)

    os.startfile(mp4_path)
    os.startfile(str(DIR_OUTPUT / f"{nome}_youtube.txt"))
    pausar("Revise o vídeo e os metadados. Tudo certo para o upload?")

    # ── 7. Playlist ──────────────────────────────────────────
    import json
    from validador import KEYS_FILE
    from validador import carregar_keys
    keys = carregar_keys()
    yt_keys = keys.get("youtube", {})

    playlists = {
        "1": ("Playlist 1", yt_keys.get("playlist_1", "")),
        "2": ("Playlist 2",   yt_keys.get("playlist_2", "")),
        "3": ("Nenhuma", ""),
    }
    print("\n  Playlist:")
    for k, (n, _) in playlists.items():
        print(f"  [{k}] {n}")
    op = input("  Escolha: ").strip()
    playlist_id = playlists.get(op, ("", ""))[1]

    # ── 8. Upload ────────────────────────────────────────────
    sep("ETAPA 7 — Upload YouTube")
    print("  🔐 Autenticando...")
    youtube = get_youtube()
    video_id = fazer_upload(youtube, mp4_path, meta["titulo"],
                            descricao_completa, meta["tags"], playlist_id)

    # ── Concluído ────────────────────────────────────────────
    sep("✅ PIPELINE CONCLUÍDO!")
    print(f"\n  🎬 https://www.youtube.com/watch?v={video_id}")
    print(f"  🔒 Publicado como PRIVADO — revise no YouTube Studio")
    print(f"  📁 {DIR_OUTPUT}")
    print("=" * 55 + "\n")

    os.startfile(str(DIR_OUTPUT))


if __name__ == "__main__":
    main()
