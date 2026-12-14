'\n=============================================================\n  YOUTUBE ANÁLISE IA — PYTHONFAZ MEDIA\n=============================================================\nColeta métricas do canal, analisa com Gemini e gera\nrelatório em PDF com recomendações estratégicas.\n\nOutput gerado em output\\:\n    analise_ia_YYYYMMDD_HHMM.pdf\n\nConfig necessária em config\\:\n    client_secrets.json\n    token.json\n=============================================================\n'

import os
import re
import json
from datetime import datetime, timezone, timedelta, date
from collections import defaultdict
from pathlib import Path

from validador import (
    validar_para_analise,
    get_key, DIR_OUTPUT, DIR_CONFIG,
)

TOKEN_FILE     = str(DIR_CONFIG / "token.json")
CLIENT_SECRETS = str(DIR_CONFIG / "client_secrets.json")

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

try:
    from zoneinfo import ZoneInfo
    FUSO_BR = ZoneInfo("America/Sao_Paulo")
except ImportError:
    FUSO_BR = None


def get_credentials():
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request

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

    return creds


def fmt_duracao(iso):
    if not iso:
        return ""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return iso
    h, mn, s = int(m.group(1) or 0), int(m.group(2) or 0), int(m.group(3) or 0)
    return f"{h:02d}:{mn:02d}:{s:02d}" if h else f"{mn:02d}:{s:02d}"


def dur_seg(iso):
    if not iso:
        return 0
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso)
    if not m:
        return 0
    return int(m.group(1) or 0)*3600 + int(m.group(2) or 0)*60 + int(m.group(3) or 0)


def coletar_videos(youtube):
    print("  📹 Buscando vídeos...")
    ch = youtube.channels().list(part="contentDetails,statistics", mine=True).execute()
    canal_stats = ch["items"][0]["statistics"]
    uploads_id  = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]

    ids, next_page = [], None
    while True:
        r = youtube.playlistItems().list(
            part="contentDetails", playlistId=uploads_id,
            maxResults=50, pageToken=next_page
        ).execute()
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        next_page = r.get("nextPageToken")
        if not next_page:
            break

    videos = []
    for i in range(0, len(ids), 50):
        r = youtube.videos().list(
            part="snippet,statistics,status,contentDetails",
            id=",".join(ids[i:i+50])
        ).execute()
        for v in r["items"]:
            sn, st, status = v["snippet"], v.get("statistics", {}), v["status"]
            if status.get("privacyStatus") != "public":
                continue
            pub_str = sn.get("publishedAt", "")
            try:
                pub_dt = datetime.strptime(pub_str, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                if FUSO_BR:
                    pub_dt = pub_dt.astimezone(FUSO_BR)
            except:
                pub_dt = None

            views = int(st.get("viewCount", 0))
            likes = int(st.get("likeCount", 0))
            coments = int(st.get("commentCount", 0))
            ds = dur_seg(v["contentDetails"].get("duration", ""))
            videos.append({
                "id": v["id"], "titulo": sn.get("title", ""),
                "pub_dt": pub_dt,
                "dia_semana": pub_dt.strftime("%A") if pub_dt else "",
                "hora": pub_dt.hour if pub_dt else -1,
                "duracao": fmt_duracao(v["contentDetails"].get("duration", "")),
                "duracao_seg": ds, "views": views, "likes": likes,
                "comentarios": coments,
                "engajamento": round((likes + coments) / max(views, 1) * 100, 3),
                "url": f"https://www.youtube.com/watch?v={v['id']}",
            })
    print(f"  ✅ {len(videos)} vídeos públicos coletados")
    return videos, canal_stats


def coletar_analytics(analytics_client, dias=90):
    hoje = date.today()
    inicio = (hoje - timedelta(days=dias)).isoformat()
    fim    = hoje.isoformat()
    try:
        r = analytics_client.reports().query(
            ids="channel==MINE", startDate=inicio, endDate=fim,
            metrics="views,estimatedMinutesWatched,subscribersGained,subscribersLost",
            dimensions="day", sort="day"
        ).execute()
        linhas = r.get("rows", [])
        return {
            "periodo_dias":       dias,
            "total_views":        sum(int(r[1]) for r in linhas),
            "horas_assistidas":   round(sum(float(r[2]) for r in linhas) / 60, 1),
            "inscritos_ganhos":   sum(int(r[3]) for r in linhas),
            "inscritos_perdidos": sum(int(r[4]) for r in linhas),
            "saldo_inscritos":    sum(int(r[3]) - int(r[4]) for r in linhas),
        }
    except Exception as e:
        print(f"  ⚠️  Analytics indisponível: {e}")
        return None


DIAS_PT = {
    "Monday": "Segunda-feira", "Tuesday": "Terca-feira",
    "Wednesday": "Quarta-feira", "Thursday": "Quinta-feira",
    "Friday": "Sexta-feira", "Saturday": "Sabado", "Sunday": "Domingo",
}


def analisar(videos):
    if not videos:
        return {}
    por_views = sorted(videos, key=lambda v: v["views"], reverse=True)
    por_engaj = sorted(videos, key=lambda v: v["engajamento"], reverse=True)
    media_v = sum(v["views"] for v in videos) / len(videos)
    media_e = sum(v["engajamento"] for v in videos) / len(videos)
    media_d = sum(v["duracao_seg"] for v in videos) / len(videos)

    dias_data = defaultdict(list)
    for v in videos:
        if v["dia_semana"]:
            dias_data[v["dia_semana"]].append(v["views"])
    dias_media = {DIAS_PT.get(d, d): round(sum(vs)/len(vs)) for d, vs in dias_data.items() if vs}
    melhor_dia = max(dias_media, key=dias_media.get) if dias_media else "N/A"

    horas_data = defaultdict(list)
    for v in videos:
        if v["hora"] >= 0:
            horas_data[v["hora"]].append(v["views"])
    horas_media = {h: round(sum(vs)/len(vs)) for h, vs in horas_data.items() if vs}
    melhor_hora = max(horas_media, key=horas_media.get) if horas_media else -1

    def faixa(s):
        if s < 120: return "Short (<2 min)"
        if s < 300: return "Curto (2-5 min)"
        if s < 480: return "Médio (5-8 min)"
        return "Longo (>8 min)"

    faixas = defaultdict(list)
    for v in videos:
        faixas[faixa(v["duracao_seg"])].append(v["views"])
    perf_dur = {k: round(sum(vs)/len(vs)) for k, vs in faixas.items()}

    return {
        "total_publicos":    len(videos),
        "media_views":       round(media_v),
        "media_engajamento": round(media_e, 3),
        "media_duracao_min": round(media_d/60, 1),
        "melhor_dia":        melhor_dia,
        "melhor_hora":       f"{melhor_hora:02d}:00" if melhor_hora >= 0 else "N/A",
        "dias_media_views":  dias_media,
        "perf_por_duracao":  perf_dur,
        "top5_views":        [{"titulo": v["titulo"], "views": v["views"], "url": v["url"]} for v in por_views[:5]],
        "top5_engajamento":  [{"titulo": v["titulo"], "engaj": v["engajamento"], "url": v["url"]} for v in por_engaj[:5]],
    }


def analisar_com_ia(stats, canal_stats, analytics):
    from google import genai
    print("  🤖 Consultando Gemini...")
    client = genai.Client(api_key=get_key("gemini", "api_key"))

    contexto = {
        "canal": {"inscritos": canal_stats.get("subscriberCount"), "views_totais": canal_stats.get("viewCount")},
        "estatisticas": stats,
        "analytics_90_dias": analytics,
    }
    prompt = f"""
Você é especialista em crescimento de canais no YouTube, com foco em produção audiovisual.
Use somente os dados fornecidos sobre o canal.

## Dados do Canal
{json.dumps(contexto, ensure_ascii=False, indent=2)}

Responda em português brasileiro com estas 5 seções:

### MELHOR DIA E HORÁRIO PARA POSTAR
Baseado nos dados reais. Sugira um calendário semanal.

### ESTRATÉGIAS DE CRESCIMENTO
5 estratégias práticas para canal muito novo em nicho do canal.

### ANÁLISE DOS VÍDEOS
O que os vídeos de maior sucesso têm em comum? Qual duração performa melhor?

### AÇÕES PRIORITÁRIAS
As 3 ações mais importantes para fazer ESSA SEMANA.

### PREVISÃO
Crescimento esperado em 3 meses seguindo as recomendações.
"""
    return client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text


def gerar_pdf(analise_ia, stats, canal_stats, analytics) -> str:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
    from reportlab.lib.enums import TA_LEFT, TA_CENTER

    nome = f"analise_ia_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    caminho = str(DIR_OUTPUT / nome)

    doc = SimpleDocTemplate(caminho, pagesize=A4,
                            leftMargin=2*cm, rightMargin=2*cm,
                            topMargin=2*cm, bottomMargin=2*cm)

    VERDE     = colors.Color(0.0, 0.55, 0.27)
    V_CLARO   = colors.Color(0.87, 0.96, 0.91)
    CINZA_ESC = colors.Color(0.15, 0.15, 0.15)
    CINZA_MED = colors.Color(0.45, 0.45, 0.45)
    CINZA_CLR = colors.Color(0.95, 0.95, 0.95)

    def s(name, **kw):
        d = dict(fontName="Helvetica", fontSize=10, leading=14, textColor=CINZA_ESC)
        d.update(kw); return ParagraphStyle(name, **d)

    s_titulo  = s("t", fontName="Helvetica-Bold", fontSize=22, textColor=VERDE, leading=26)
    s_sub     = s("sb", fontSize=11, textColor=CINZA_MED)
    s_secao   = s("sc", fontName="Helvetica-Bold", fontSize=13, textColor=VERDE, leading=18)
    s_corpo   = s("c", fontSize=10, leading=15, spaceAfter=4)
    s_negrito = s("n", fontName="Helvetica-Bold", fontSize=10)
    s_pequeno = s("p", fontSize=8, textColor=CINZA_MED)
    s_center  = s("cc", fontSize=10, alignment=TA_CENTER)
    s_kpi_n   = s("kn", fontName="Helvetica-Bold", fontSize=20, textColor=VERDE, alignment=TA_CENTER, leading=24)
    s_kpi_l   = s("kl", fontSize=8, textColor=CINZA_MED, alignment=TA_CENTER)

    W = A4[0] - 4*cm
    story = []

    story.append(Paragraph("PythonFaz Media", s_titulo))
    story.append(Paragraph("Análise Inteligente do Canal", s_sub))
    story.append(Paragraph(f"Gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}  |  Gemini AI", s_pequeno))
    story.append(HRFlowable(width="100%", thickness=2, color=VERDE, spaceAfter=12))

    # KPIs
    kpi_data = [
        [Paragraph(canal_stats.get("subscriberCount","0"), s_kpi_n),
         Paragraph(str(stats.get("total_publicos",0)), s_kpi_n),
         Paragraph(str(stats.get("media_views",0)), s_kpi_n)],
        [Paragraph("Inscritos", s_kpi_l),
         Paragraph("Vídeos Públicos", s_kpi_l),
         Paragraph("Média Views/Vídeo", s_kpi_l)],
    ]
    kpi_t = Table(kpi_data, colWidths=[W/3]*3)
    kpi_t.setStyle(TableStyle([
        ("BACKGROUND",(0,0),(-1,-1),CINZA_CLR),
        ("BACKGROUND",(0,0),(-1,0),V_CLARO),
        ("BOX",(0,0),(-1,-1),0.5,VERDE),
        ("VALIGN",(0,0),(-1,-1),"MIDDLE"),
        ("TOPPADDING",(0,0),(-1,-1),8),
        ("BOTTOMPADDING",(0,0),(-1,-1),8),
    ]))
    story.append(kpi_t)
    story.append(Spacer(1, 0.5*cm))

    # Analytics
    if analytics:
        story.append(Paragraph("Analytics — Últimos 90 Dias", s_secao))
        an_data = [["Métrica", "Valor"],
            ["Views no período",   f"{analytics['total_views']:,}".replace(",",".")],
            ["Horas assistidas",   f"{analytics['horas_assistidas']:,}".replace(",",".")],
            ["Inscritos ganhos",   f"+{analytics['inscritos_ganhos']}"],
            ["Saldo de inscritos", f"{analytics['saldo_inscritos']:+}"],
        ]
        an_t = Table(an_data, colWidths=[W*0.6, W*0.4])
        an_t.setStyle(TableStyle([
            ("BACKGROUND",(0,0),(-1,0),VERDE),("TEXTCOLOR",(0,0),(-1,0),colors.white),
            ("FONTNAME",(0,0),(-1,0),"Helvetica-Bold"),
            ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white, CINZA_CLR]),
            ("GRID",(0,0),(-1,-1),0.3,colors.Color(0.8,0.8,0.8)),
            ("TOPPADDING",(0,0),(-1,-1),6),("BOTTOMPADDING",(0,0),(-1,-1),6),
            ("LEFTPADDING",(0,0),(-1,-1),10),
        ]))
        story.append(an_t)
        story.append(Spacer(1, 0.5*cm))

    # Análise IA
    story.append(HRFlowable(width="100%", thickness=2, color=VERDE, spaceBefore=6, spaceAfter=10))
    story.append(Paragraph("Análise e Recomendações — Gemini AI", s_secao))

    bloco = []
    def flush(bloco):
        for l in bloco:
            l = l.strip()
            if not l: continue
            if l.startswith(("- ", "* ", "• ")):
                story.append(Paragraph(f"&nbsp;&nbsp;&bull; {l[2:]}", s_corpo))
            elif re.match(r"^\d+[\.\)]\s", l):
                story.append(Paragraph(f"&nbsp;&nbsp;{l}", s_corpo))
            else:
                story.append(Paragraph(l, s_corpo))
        story.append(Spacer(1, 0.2*cm))

    for linha in analise_ia.split("\n"):
        l = linha.strip()
        if l.startswith("###") or l.startswith("##"):
            flush(bloco); bloco = []
            titulo = re.sub(r"^#+\s*", "", l).strip()
            story.append(Spacer(1, 0.3*cm))
            story.append(Paragraph(titulo, s_negrito))
            story.append(HRFlowable(width="100%", thickness=0.5, color=V_CLARO, spaceAfter=4))
        else:
            l_clean = re.sub(r"\*\*(.+?)\*\*", r"\1", l)
            l_clean = re.sub(r"\*(.+?)\*", r"\1", l_clean)
            bloco.append(l_clean)
    flush(bloco)

    story.append(HRFlowable(width="100%", thickness=1, color=CINZA_MED))
    story.append(Paragraph(
        f"PythonFaz Media  |  {datetime.now().strftime('%d/%m/%Y')}  |  Powered by Gemini AI",
        s_pequeno
    ))

    doc.build(story)
    print(f"  ✅ PDF salvo: {nome}")
    return caminho


def main():
    print("\n" + "=" * 55)
    print("  YOUTUBE ANÁLISE IA — PYTHONFAZ MEDIA")
    print("=" * 55)

    validar_para_analise()

    from googleapiclient.discovery import build
    print("  🔐 Autenticando...")
    creds    = get_credentials()
    youtube  = build("youtube", "v3", credentials=creds)
    analytics_client = build("youtubeAnalytics", "v2", credentials=creds)

    videos, canal_stats = coletar_videos(youtube)
    print("  📊 Coletando Analytics (90 dias)...")
    analytics = coletar_analytics(analytics_client)
    stats = analisar(videos)

    print(f"  Melhor dia    : {stats.get('melhor_dia','N/A')}")
    print(f"  Melhor horário: {stats.get('melhor_hora','N/A')}")
    print(f"  Média views   : {stats.get('media_views',0):,}")

    analise_ia = analisar_com_ia(stats, canal_stats, analytics)
    caminho = gerar_pdf(analise_ia, stats, canal_stats, analytics)

    os.startfile(caminho)


if __name__ == "__main__":
    main()
