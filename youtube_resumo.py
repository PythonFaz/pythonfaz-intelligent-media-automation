"""
=============================================================
  YOUTUBE RESUMO - PYTHONFAZ MEDIA
=============================================================
Gera planilha Excel com todos os videos do canal
(publicados, agendados, privados) e envia por e-mail.

Output gerado em output:
    media_resumo_YYYYMMDD.xlsx

Config necessaria em config:
    client_secrets.json
    token_resumo.json   - gerado automaticamente na 1a vez
=============================================================
"""

import os
import re
import base64
from datetime import datetime
from pathlib import Path
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email.mime.text import MIMEText
from email import encoders

from validador import (
    validar_para_resumo,
    get_key, DIR_OUTPUT, DIR_CONFIG,
)

import json
from validador import KEYS_FILE

TOKEN_FILE     = str(DIR_CONFIG / "token_resumo.json")
CLIENT_SECRETS = str(DIR_CONFIG / "client_secrets.json")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]


def get_credentials():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request

    creds = None
    if Path(TOKEN_FILE).exists():
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        # Se o token expirou mas tem refresh_token, tenta renovar
        # Se falhar (ex: scope mudou), força novo login
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception:
                print("  ⚠️  Token expirado ou com scopes inválidos — refazendo login...")
                creds = None

        if not creds:
            flow = InstalledAppFlow.from_client_secrets_file(CLIENT_SECRETS, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as f:
            f.write(creds.to_json())
        print("  ✅ Token salvo")

    return creds


DIAS_PT = {
    "Monday": "Segunda", "Tuesday": "Terca", "Wednesday": "Quarta",
    "Thursday": "Quinta", "Friday": "Sexta", "Saturday": "Sabado", "Sunday": "Domingo"
}

def fmt_data(s):
    """Retorna string completa para compatibilidade (usada na ordenacao)."""
    try:
        from datetime import timezone, timedelta
        utc = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        brasilia = utc + timedelta(hours=-3)
        return brasilia.strftime("%Y-%m-%d %H:%M")  # formato ISO para ordenacao correta
    except:
        return s

def fmt_data_partes(s) -> tuple:
    """Retorna (data_br, hora, dia_semana) para colunas separadas."""
    try:
        from datetime import timezone, timedelta
        utc = datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        brasilia = utc + timedelta(hours=-3)
        data     = brasilia.strftime("%d/%m/%Y")
        hora     = brasilia.strftime("%H:%M")
        dia      = DIAS_PT.get(brasilia.strftime("%A"), "")
        return data, hora, dia
    except:
        return s, "", ""

def tipo_video(duracao_iso: str, titulo: str = "") -> str:
    """
    Retorna 'Short' ou 'Longo'.
    Criterios:
      - Duracao <= 180s (3 min) — limite atual do YouTube Shorts
      - OU titulo contem #shorts ou #short
    """
    if not duracao_iso:
        return ""
    import re as _re
    m = _re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", duracao_iso)
    if not m:
        return ""
    h  = int(m.group(1) or 0)
    mn = int(m.group(2) or 0)
    s  = int(m.group(3) or 0)
    total_s = h * 3600 + mn * 60 + s
    tem_hashtag = bool(_re.search(r"#shorts?", titulo, _re.IGNORECASE))
    return "Short" if total_s <= 180 or tem_hashtag else "Longo"


def fmt_duracao(iso):
    if not iso:
        return ""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return iso
    h, mn, s = int(m.group(1) or 0), int(m.group(2) or 0), int(m.group(3) or 0)
    return f"{h:02d}:{mn:02d}:{s:02d}" if h else f"{mn:02d}:{s:02d}"


def get_todos_videos(youtube):
    ch = youtube.channels().list(part="contentDetails", mine=True).execute()
    uploads_id = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]

    # Fonte 1: playlist de uploads (principal)
    ids_raw, next_page = [], None
    while True:
        r = youtube.playlistItems().list(
            part="contentDetails", playlistId=uploads_id,
            maxResults=50, pageToken=next_page
        ).execute()
        ids_raw += [i["contentDetails"]["videoId"] for i in r["items"]]
        next_page = r.get("nextPageToken")
        if not next_page:
            break

    # Fonte 2: search.list com forMine=True — captura vídeos fora da playlist
    # Busca separada para públicos e privados
    ids_search = []
    for ordem in ("date",):
        next_page = None
        while True:
            try:
                r = youtube.search().list(
                    part="id",
                    forMine=True,
                    type="video",
                    maxResults=50,
                    order=ordem,
                    pageToken=next_page
                ).execute()
                ids_search += [i["id"]["videoId"] for i in r.get("items", [])
                               if i["id"].get("kind") == "youtube#video"]
                next_page = r.get("nextPageToken")
                if not next_page:
                    break
            except Exception as e:
                print(f"  ⚠️  search.list falhou: {e}")
                break

    # Junta as duas fontes e deduplica
    todos_raw = ids_raw + ids_search
    seen = set()
    ids = [x for x in todos_raw if not (x in seen or seen.add(x))]

    diff_playlist = len(ids) - len(set(ids_raw))
    if diff_playlist > 0:
        print(f"  ℹ️  {diff_playlist} vídeo(s) encontrado(s) fora da playlist de uploads")
    dupl = len(todos_raw) - len(ids)
    if dupl > 0:
        print(f"  ℹ️  {dupl} duplicata(s) removida(s)")
    print(f"  ✅ {len(ids)} vídeos únicos encontrados no canal")

    publicos, agendados, privados, ignorados = [], [], [], []
    for i in range(0, len(ids), 50):
        r = youtube.videos().list(
            part="snippet,statistics,status,contentDetails",
            id=",".join(ids[i:i+50])
        ).execute()
        for v in r["items"]:
            sn, st, status = v["snippet"], v.get("statistics", {}), v["status"]
            priv       = status.get("privacyStatus", "")
            publish_at = status.get("publishAt", "")
            titulo     = sn.get("title", "")[:50]

            dur_iso  = v.get("contentDetails", {}).get("duration", "")
            pub_str  = sn.get("publishedAt", "")
            d, h, dia = fmt_data_partes(pub_str)
            base = {
                "id": v["id"], "titulo": sn.get("title", ""),
                "url": f"https://www.youtube.com/watch?v={v['id']}",
                "duracao": fmt_duracao(dur_iso),
                "tipo": tipo_video(dur_iso, sn.get("title", "")),
                "views": int(st.get("viewCount", 0)),
                "likes": int(st.get("likeCount", 0)),
                "comentarios": int(st.get("commentCount", 0)),
                "_data": d, "_hora": h, "_dia": dia,
            }

            if priv == "public":
                publicos.append({**base, "publicado_em": fmt_data(pub_str)})
            elif publish_at:
                d2, h2, dia2 = fmt_data_partes(publish_at)
                agendados.append({**base,
                    "agendado_em": fmt_data(publish_at),
                    "_data": d2, "_hora": h2, "_dia": dia2,
                })
            elif priv in ("private", "unlisted"):
                privados.append({**base, "status_real": "Privado" if priv == "private" else "Nao listado"})
            else:
                # Status desconhecido — captura tudo que escapar
                ignorados.append({**base, "status_real": priv or "desconhecido"})

    if ignorados:
        print(f"  ⚠️  {len(ignorados)} vídeo(s) com status desconhecido (veja o debug):")
        for v in ignorados:
            print(f"     [{v['status_real']}] {v['titulo'][:60]}")
        privados.extend(ignorados)  # garante que aparecem na planilha

    total_capturado = len(publicos) + len(agendados) + len(privados)
    if total_capturado < len(ids):
        print(f"  ⚠️  {len(ids) - total_capturado} vídeo(s) não retornados pela API videos.list")
        print(f"       Isso pode indicar vídeos deletados ou removidos pelo YouTube.")

    return publicos, agendados, privados


def criar_planilha(publicos, agendados, privados) -> str:
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    hf = Font(name="Arial", bold=True, color="FFFFFF", size=11)
    center = Alignment(horizontal="center", vertical="center")
    thin   = Side(style="thin", color="D0D0D0")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    fills = {
        "pub":  PatternFill("solid", start_color="C00000"),
        "sch":  PatternFill("solid", start_color="1F4E79"),
        "priv": PatternFill("solid", start_color="404040"),
    }

    def build_sheet(ws, headers, widths, fill, rows, dados_fn, cores):
        for col, (h, w) in enumerate(zip(headers, widths), 1):
            c = ws.cell(1, col, h)
            c.font = hf; c.fill = fill; c.alignment = center; c.border = border
            ws.column_dimensions[get_column_letter(col)].width = w
        ws.row_dimensions[1].height = 22
        for i, v in enumerate(rows, 1):
            row = i + 1
            for col, val in enumerate(dados_fn(v), 1):
                c = ws.cell(row, col, val)
                c.fill = PatternFill("solid", start_color=cores[i % 2])
                c.border = border
                c.font = Font(name="Arial", size=10)
                c.alignment = center if col != 2 else Alignment(horizontal="left", vertical="center")
            ws.row_dimensions[row].height = 18

    ws1 = wb.active; ws1.title = "Publicados"
    pub_ord = sorted(publicos, key=lambda x: x["publicado_em"])
    build_sheet(ws1,
        ["#", "Título", "Data", "Hora", "Dia", "Tipo", "Duração", "Views", "Likes", "Comentários", "URL"],
        [5, 50, 13, 8, 12, 8, 10, 12, 10, 14, 45], fills["pub"], pub_ord,
        lambda v: [pub_ord.index(v)+1, v["titulo"],
                   v.get("_data",""), v.get("_hora",""), v.get("_dia",""),
                   v.get("tipo",""),
                   v["duracao"], v["views"], v["likes"], v["comentarios"], v["url"]],
        ["FFFFFF", "F5F5F5"])

    ws2 = wb.create_sheet("Agendados")
    sch_ord = sorted(agendados, key=lambda x: x["agendado_em"])
    build_sheet(ws2,
        ["#", "Título", "Data", "Hora", "Dia", "Tipo", "Duração", "URL"],
        [5, 55, 13, 8, 12, 8, 10, 45], fills["sch"], sch_ord,
        lambda v: [sch_ord.index(v)+1, v["titulo"],
                   v.get("_data",""), v.get("_hora",""), v.get("_dia",""),
                   v.get("tipo",""),
                   v["duracao"], v["url"]],
        ["FFFFFF", "EEF4FF"])

    ws3 = wb.create_sheet("Privados")
    priv_ord = sorted(privados, key=lambda x: x.get("publicado_em", x.get("agendado_em", "")))
    build_sheet(ws3,
        ["#", "Título", "Data", "Hora", "Dia", "Tipo", "Status", "Duração", "URL"],
        [5, 55, 13, 8, 12, 8, 12, 10, 45], fills["priv"], priv_ord,
        lambda v: [priv_ord.index(v)+1, v["titulo"],
                   v.get("_data",""), v.get("_hora",""), v.get("_dia",""),
                   v.get("tipo",""),
                   v.get("status_real","Privado"), v["duracao"], v["url"]],
        ["FFFFFF", "F0F0F0"])

    ws4 = wb.create_sheet("Resumo")
    ws4.column_dimensions["A"].width = 32; ws4.column_dimensions["B"].width = 20
    ws4.cell(1,1,"📊 Resumo — PythonFaz Media").font = Font(name="Arial", bold=True, size=13, color="C00000")
    ws4.merge_cells("A1:B1"); ws4.row_dimensions[1].height = 28
    for row, (label, val) in enumerate([
        ("Gerado em", datetime.now().strftime("%d/%m/%Y %H:%M")),
        ("Vídeos publicados", len(publicos)),
        ("Vídeos agendados",  len(agendados)),
        ("Vídeos privados",   len(privados)),
    ], 2):
        ws4.cell(row, 1, label).font = Font(name="Arial", size=11)
        ws4.cell(row, 2, val).font   = Font(name="Arial", bold=True, size=11)

    nome = f"media_resumo_{datetime.now().strftime('%Y%m%d')}.xlsx"
    caminho = str(DIR_OUTPUT / nome)
    wb.save(caminho)
    print(f"  ✅ Planilha: {nome}")
    return caminho


def enviar_email(gmail, caminho: str, publicos, agendados, privados):
    from validador import carregar_keys
    keys = carregar_keys()
    destinatario = keys.get("youtube", {}).get("email_relatorio", "")
    if not destinatario:
        print("  ⚠️  Email não configurado em keys.json")
        return

    data_hora = datetime.now().strftime("%d/%m/%Y às %H:%M")
    assunto   = f"📊 Relatório YouTube — PythonFaz Media ({datetime.now().strftime('%d/%m/%Y')})"
    corpo_html = f"""
    <html><body style="font-family:Arial,sans-serif;color:#333;">
      <h2 style="color:#C00000;">📊 Relatório do Canal</h2>
      <p>Gerado em <strong>{data_hora}</strong>.</p>
      <table border="1" cellpadding="8" cellspacing="0" style="border-collapse:collapse;">
        <tr style="background:#C00000;color:#fff;"><th>Categoria</th><th>Qtd</th></tr>
        <tr><td>✅ Publicados</td><td><strong>{len(publicos)}</strong></td></tr>
        <tr><td>🕐 Agendados</td><td><strong>{len(agendados)}</strong></td></tr>
        <tr><td>🔒 Privados</td><td><strong>{len(privados)}</strong></td></tr>
      </table>
    </body></html>"""

    msg = MIMEMultipart()
    msg["To"] = destinatario; msg["Subject"] = assunto
    msg.attach(MIMEText(corpo_html, "html"))
    with open(caminho, "rb") as f:
        part = MIMEBase("application", "octet-stream"); part.set_payload(f.read())
    encoders.encode_base64(part)
    part.add_header("Content-Disposition", f'attachment; filename="{Path(caminho).name}"')
    msg.attach(part)
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    if input(f"Enviar relatório a {destinatario}? [s/N] ").lower() != "s":
        return
    gmail.users().messages().send(userId="me", body={"raw": raw}).execute()
    print(f"  ✅ E-mail enviado para: {destinatario}")


def main():
    print("\n" + "=" * 55)
    print("  YOUTUBE RESUMO — PYTHONFAZ MEDIA")
    print("=" * 55)

    validar_para_resumo()

    from googleapiclient.discovery import build
    print("  🔐 Autenticando...")
    creds   = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)
    gmail   = build("gmail",   "v1", credentials=creds)

    print("  📹 Buscando vídeos...")
    publicos, agendados, privados = get_todos_videos(youtube)
    print(f"  ✅ {len(publicos)} publicados | {len(agendados)} agendados | {len(privados)} privados")

    caminho = criar_planilha(publicos, agendados, privados)
    enviar_email(gmail, caminho, publicos, agendados, privados)

    os.startfile(str(DIR_OUTPUT))


if __name__ == "__main__":
    main()
