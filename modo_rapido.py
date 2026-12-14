'\n=============================================================\n  MODO RÁPIDO — PYTHONFAZ MEDIA\n=============================================================\nFluxo automático, sem pausas, para quando não há tempo para\nedição/revisão manual. Usa sempre estes defaults:\n\n    • Arquivo   → o que estiver em input\\ (input.docx ou primeiro\n                  MP4/MP3 encontrado)\n    • Imagens   → NÃO usa (fundo preto ou blur automático)\n    • Revisão   → NENHUMA (aceita a 1ª sugestão do Gemini)\n    • Texto     → ORIGINAL, sem resumir/adaptar\n    • Upload    → YouTube, PRIVADO, sem playlist\n\nSub-fluxos:\n    [1] Áudio + Short   input.docx → mp3 → short 9:16 legendado → upload\n    [2] Short direto    mp4/mp3 pronto → short 9:16 legendado → upload\n    [3] Longo direto    mp4 pronto → legendado (mesma proporção) → upload\n\nReaproveita as funções já existentes em produzir_audio.py,\nlegendas_shorts.py e legendas_longos.py — não duplica a lógica de\ntranscrição, ffmpeg, etc.\n=============================================================\n'

import os
from pathlib import Path

from validador import get_key, DIR_INPUT, DIR_OUTPUT, DIR_CONFIG

import produzir_audio as PA
import legendas_shorts as LS
import legendas_longos as LL

# =============================================================
#  CONFIG YOUTUBE (mesmo padrão do pipeline_completo.py)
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

RODAPE = ("✅ INSCREVA-SE NO CANAL:\n"
          "\n"
          "\n"
          "")

PROMPT_METADADOS = """\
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
"""


# =============================================================
#  SELEÇÃO AUTOMÁTICA DE ARQUIVO
# =============================================================

def escolher_docx() -> Path | None:
    p = DIR_INPUT / "input.docx"
    return p if p.exists() else None


def escolher_video_ou_audio() -> Path | None:
    candidatos = sorted(
        f for f in DIR_INPUT.iterdir()
        if f.is_file() and f.suffix.lower() in (".mp4", ".mp3")
    )
    if not candidatos:
        return None
    if len(candidatos) > 1:
        print(f"  ⚠️  Vários arquivos em input\\, usando o primeiro: {candidatos[0].name}")
    return candidatos[0]


def escolher_mp4() -> Path | None:
    candidatos = sorted(
        f for f in DIR_INPUT.iterdir()
        if f.is_file() and f.suffix.lower() == ".mp4"
    )
    if not candidatos:
        return None
    if len(candidatos) > 1:
        print(f"  ⚠️  Vários arquivos em input\\, usando o primeiro: {candidatos[0].name}")
    return candidatos[0]


# =============================================================
#  METADADOS SEM REVISÃO
# =============================================================

def gerar_metadados_sem_revisao(ass_path: str, nome_base: str, extrair_texto_fn) -> dict:
    """Gera título/descrição/hashtags com Gemini e salva direto, sem loop de revisão."""
    from google import genai
    client = genai.Client(api_key=get_key("gemini", "api_key"))

    transcricao = extrair_texto_fn(ass_path)
    print("  🤖 Gerando metadados YouTube com Gemini (sem revisão)...")

    resposta = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=PROMPT_METADADOS.format(transcricao=transcricao),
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
        "=" * 55, "  METADADOS PARA O YOUTUBE (modo rápido — sem revisão)", "=" * 55, "",
        "📌 TÍTULO SUGERIDO:", f"   {meta['titulo']}", "",
        "📄 DESCRIÇÃO:", f"   {meta['resumo']}", "", RODAPE, "",
        "🏷️  HASHTAGS:", f"   {meta['hashtags']}", "", "=" * 55,
    ])
    caminho = DIR_OUTPUT / f"{nome_base}_youtube.txt"
    caminho.write_text(conteudo, encoding="utf-8")
    print(f"  ✅ Título: {meta['titulo']}")
    return meta


# =============================================================
#  UPLOAD (privado, sem playlist)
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
            try:
                creds.refresh(Request())
            except Exception:
                print("  ⚠️  Token expirado ou revogado — refazendo login...")
                creds = None
        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES_YT)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print("  ✅ Token salvo")
    return build("youtube", "v3", credentials=creds)


def fazer_upload(youtube, mp4_path: str, titulo: str, descricao: str, tags: list[str]) -> str:
    from googleapiclient.http import MediaFileUpload
    print("  📤 Iniciando upload...")
    body = {
        "snippet": {"title": titulo, "description": descricao,
                    "tags": tags, "categoryId": CATEGORY_ID},
        "status":  {"privacyStatus": PRIVACIDADE, "selfDeclaredMadeForKids": PARA_CRIANCAS},
    }
    media = MediaFileUpload(mp4_path, mimetype="video/mp4",
                             resumable=True, chunksize=1024 * 1024 * 5)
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
    return video_id


def fazer_upload_padrao(mp4_path: Path, meta: dict):
    if not mp4_path.exists():
        print(f"  ❌ Vídeo final não encontrado: {mp4_path.name}")
        return

    descricao_completa = f"{meta['resumo']}\n\n{RODAPE}\n\n{meta['hashtags']}"
    tags = [t.lstrip("#") for t in meta["hashtags"].split() if t.startswith("#")]

    print("\n" + "=" * 55)
    print("  UPLOAD YOUTUBE — PRIVADO — SEM PLAYLIST")
    print("=" * 55)

    youtube = get_youtube()
    video_id = fazer_upload(youtube, str(mp4_path), meta["titulo"], descricao_completa, tags)
    print(f"\n  🎬 https://www.youtube.com/watch?v={video_id}")
    print(f"  🔒 Publicado como PRIVADO, sem playlist — revise no YouTube Studio")
    os.startfile(str(DIR_OUTPUT))


# =============================================================
#  SUB-FLUXOS
# =============================================================

def fluxo_audio_short():
    print("\n" + "=" * 55)
    print("  MODO RÁPIDO — ÁUDIO + SHORT")
    print("=" * 55)

    if not escolher_docx():
        print("  ❌ input.docx não encontrado em input\\")
        return

    texto_original = PA.ler_docx()
    print("  ✅ Usando texto original, sem resumir.")

    meta_nome = PA.gerar_metadados(texto_original)
    nome_base = meta_nome["nome"]

    texto_completo = f"{PA.FALA_OLA}\n{texto_original}\n{PA.FALA_DESPEDIDA}"

    caminho_mp3 = DIR_OUTPUT / f"{nome_base}.mp3"
    PA.gerar_audio(texto_completo, str(caminho_mp3))
    PA.salvar_youtube_txt(meta_nome, nome_base)
    PA.salvar_roteiro(texto_completo, nome_base)

    ass_path = LS.pipeline_gerar_ass(caminho_mp3)
    if not ass_path:
        print("  ❌ Falha ao gerar legendas.")
        return

    LS.pipeline_queimar(caminho_mp3, ass_path)  # sem imagens (temp_externo=None)

    meta_yt = gerar_metadados_sem_revisao(ass_path, nome_base, LS.extrair_texto_ass)

    mp4_final = DIR_OUTPUT / f"{nome_base}_short.mp4"
    fazer_upload_padrao(mp4_final, meta_yt)


def fluxo_short_direto():
    print("\n" + "=" * 55)
    print("  MODO RÁPIDO — SHORT DIRETO")
    print("=" * 55)

    arquivo = escolher_video_ou_audio()
    if not arquivo:
        print("  ⚠️  Nenhum MP4/MP3 em input\\")
        return
    print(f"  ✅ Arquivo: {arquivo.name}")

    ass_path = LS.pipeline_gerar_ass(arquivo)
    if not ass_path:
        print("  ❌ Falha ao gerar legendas.")
        return

    LS.pipeline_queimar(arquivo, ass_path)  # sem imagens

    meta_yt = gerar_metadados_sem_revisao(ass_path, arquivo.stem, LS.extrair_texto_ass)

    mp4_final = DIR_OUTPUT / f"{arquivo.stem}_short.mp4"
    fazer_upload_padrao(mp4_final, meta_yt)


def fluxo_longo_direto():
    print("\n" + "=" * 55)
    print("  MODO RÁPIDO — LONGO DIRETO")
    print("=" * 55)

    arquivo = escolher_mp4()
    if not arquivo:
        print("  ⚠️  Nenhum MP4 em input\\")
        return
    print(f"  ✅ Arquivo: {arquivo.name}")

    ass_path = LL.pipeline_gerar_ass(arquivo)
    if not ass_path:
        print("  ❌ Falha ao gerar legendas.")
        return

    LL.pipeline_queimar(arquivo, ass_path)

    meta_yt = gerar_metadados_sem_revisao(ass_path, arquivo.stem, LL.extrair_texto_ass)

    mp4_final = DIR_OUTPUT / f"{arquivo.stem}_legendado.mp4"
    fazer_upload_padrao(mp4_final, meta_yt)


# =============================================================
#  MENU
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  MODO RÁPIDO — PYTHONFAZ MEDIA")
    print("  Sem revisão · sem imagens · texto original · upload privado")
    print("=" * 55)
    print("\n  [1] Áudio + Short   input.docx → mp3 → short legendado → upload")
    print("  [2] Short direto    mp4/mp3 pronto → short legendado → upload")
    print("  [3] Longo direto    mp4 pronto → legendado → upload")
    print("  [0] Voltar")
    print()
    op = input("  Opção: ").strip()

    if op == "1":
        fluxo_audio_short()
    elif op == "2":
        fluxo_short_direto()
    elif op == "3":
        fluxo_longo_direto()
    elif op == "0":
        return
    else:
        print("  ⚠️  Opção inválida.")


if __name__ == "__main__":
    main()
