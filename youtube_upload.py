'\n=============================================================\n  YOUTUBE UPLOAD — PYTHONFAZ MEDIA\n=============================================================\nFaz upload de um MP4 da pasta input\\ para o You11Tube.\n\nInput esperado em input\\:\n    *.mp4\n    [nome]_youtube.txt  ← título/descrição gerado pelos outros scripts\n                           (opcional — pode preencher manualmente)\n\nConfig necessária em config\\:\n    client_secrets.json\n    token_upload.json   ← gerado automaticamente na 1ª vez\n=============================================================\n'

import os
from pathlib import Path

from validador import (
    validar_para_upload,
    get_key, DIR_INPUT, DIR_OUTPUT, DIR_CONFIG,
)

TOKEN_FILE      = str(DIR_CONFIG / "token_upload.json")
CLIENT_SECRETS  = str(DIR_CONFIG / "client_secrets.json")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
]

PRIVACIDADE   = "private"   # private | public | unlisted
PARA_CRIANCAS = False
CATEGORY_ID   = os.getenv("MEDIA_CATEGORY_ID", "27")        # 25 = Education


def get_youtube():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build

    creds = None
    if Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                print("  ⚠️  Token expirado ou revogado — refazendo login...")
                creds = None

        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print("  ✅ Token salvo")

    return build("youtube", "v3", credentials=creds)


def ler_youtube_txt(nome_stem: str) -> dict:
    """Tenta ler metadados do [nome]_youtube.txt gerado pelos outros scripts."""
    caminho = DIR_OUTPUT / f"{nome_stem}_youtube.txt"
    if not caminho.exists():
        caminho = DIR_INPUT / f"{nome_stem}_youtube.txt"
    if not caminho.exists():
        return {}

    meta = {"titulo": "", "resumo": "", "hashtags": ""}
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if linha.strip().startswith("TÍTULO SUGERIDO:"):
            pass  # linha de cabeçalho
        elif linha.strip().startswith("📌"):
            pass
        elif linha.strip().startswith("DESCRIÇÃO:"):
            pass
        elif linha.strip().startswith("📄"):
            pass
        elif linha.strip().startswith("HASHTAGS:"):
            pass
        elif linha.strip().startswith("🏷️"):
            pass
        # Lê as linhas de conteúdo (indentadas com 3 espaços)
        elif linha.startswith("   ") and not linha.startswith("   ="):
            texto = linha.strip()
            if texto and not meta["titulo"]:
                meta["titulo"] = texto
            elif texto and not meta["resumo"] and "http" not in texto and "#" not in texto:
                meta["resumo"] = texto
            elif texto and "#" in texto:
                meta["hashtags"] = texto

    return meta


def fazer_upload(youtube, video_path: str, titulo: str, descricao: str,
                 tags: list[str], playlist_id: str):
    from googleapiclient.http import MediaFileUpload

    print(f"\n  📤 Iniciando upload: {Path(video_path).name}")
    body = {
        "snippet": {
            "title":       titulo,
            "description": descricao,
            "tags":        tags,
            "categoryId":  CATEGORY_ID,
        },
        "status": {
            "privacyStatus":           PRIVACIDADE,
            "selfDeclaredMadeForKids": PARA_CRIANCAS,
        }
    }
    media = MediaFileUpload(video_path, mimetype="video/mp4",
                            resumable=True, chunksize=1024*1024*5)
    from portfolio_tools import confirmar_upload
    confirmar_upload()
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)

    response = None
    while response is None:
        status, response = request.next_chunk()
        if status:
            print(f"  ⏳ Enviando... {int(status.progress() * 100)}%", end="\r")

    video_id = response["id"]
    print(f"\n  ✅ Upload concluído! → https://www.youtube.com/watch?v={video_id}")
    return video_id


def adicionar_playlist(youtube, video_id: str, playlist_id: str):
    if not playlist_id:
        return
    youtube.playlistItems().insert(
        part="snippet",
        body={"snippet": {"playlistId": playlist_id,
                          "resourceId": {"kind": "youtube#video", "videoId": video_id}}}
    ).execute()
    print("  ✅ Adicionado à playlist")


def main():
    print("\n" + "=" * 55)
    print("  YOUTUBE UPLOAD — PYTHONFAZ MEDIA")
    print("=" * 55)

    validar_para_upload()

    # Lista MP4s em input\
    mp4s = sorted([f for f in DIR_INPUT.iterdir()
                   if f.is_file() and f.suffix.lower() == ".mp4"])
    if not mp4s:
        print("  ❌ Nenhum MP4 em input\\")
        return

    print(f"\n  Arquivos em input\\:\n")
    for i, f in enumerate(mp4s):
        tamanho = f.stat().st_size / (1024 * 1024)
        print(f"  [{i+1}] {f.name}  ({tamanho:.1f} MB)")
    print("=" * 55)

    while True:
        op = input("  Escolha (número): ").strip()
        if op.isdigit() and 1 <= int(op) <= len(mp4s):
            arquivo = mp4s[int(op) - 1]
            break
        print("  ⚠️  Opção inválida.")

    # Tenta carregar metadados do _youtube.txt
    meta = ler_youtube_txt(arquivo.stem)

    print(f"\n  Arquivo  : {arquivo.name}")
    print(f"  Tamanho  : {arquivo.stat().st_size / (1024*1024):.1f} MB")
    print()

    # Título
    titulo_default = meta.get("titulo", "")
    if titulo_default:
        print(f"  Título sugerido: {titulo_default}")
        confirma = input("  Usar este título? (Enter = sim, ou digite outro): ").strip()
        titulo = confirma if confirma else titulo_default
    else:
        titulo = input("  Título do vídeo: ").strip()

    # Descrição
    resumo = meta.get("resumo", "")
    hashtags = meta.get("hashtags", "")
    rodape = ("✅ INSCREVA-SE NO CANAL:\n"
              "\n"
              "\n"
              "")
    descricao = f"{resumo}\n\n{rodape}\n\n{hashtags}"

    # Playlist
    keys = {}
    try:
        import json
        from validador import KEYS_FILE
        from validador import carregar_keys
        keys = carregar_keys()
    except Exception:
        pass

    playlists = {
        "1": ("Playlist 1", keys.get("youtube", {}).get("playlist_1", "")),
        "2": ("Playlist 2",   keys.get("youtube", {}).get("playlist_2", "")),
        "3": ("Nenhuma", ""),
    }
    print("\n  Playlist:")
    for k, (nome, _) in playlists.items():
        print(f"  [{k}] {nome}")
    op_pl = input("  Escolha: ").strip()
    playlist_id = playlists.get(op_pl, ("", ""))[1]

    # Confirmação final
    print(f"\n  {'─'*50}")
    print(f"  Título    : {titulo}")
    print(f"  Acesso    : {PRIVACIDADE.upper()}")
    print(f"  Playlist  : {playlists.get(op_pl, ('Nenhuma',))[0]}")
    print(f"  {'─'*50}")
    confirma = input("\n  Confirmar upload? (s/n): ").strip().lower()
    if confirma != "s":
        print("  ❌ Upload cancelado.")
        return

    print("\n  🔐 Autenticando...")
    youtube = get_youtube()
    video_id = fazer_upload(youtube, str(arquivo), titulo, descricao,
                            [t.replace("#", "").strip() for t in hashtags.split()],
                            playlist_id)
    adicionar_playlist(youtube, video_id, playlist_id)

    print("\n" + "=" * 55)
    print("  ✅ PRONTO!")
    print(f"  🔒 Publicado como PRIVADO — revise no YouTube Studio")
    print(f"  https://www.youtube.com/watch?v={video_id}")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
