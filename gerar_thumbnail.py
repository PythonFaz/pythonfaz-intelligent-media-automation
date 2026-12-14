'\n=============================================================\n  GERAR THUMBNAIL — PYTHONFAZ MEDIA\n=============================================================\nGera thumbnail 1280x720 para videos longos com:\n  - Fundo laranja do canal (thumb_fundo.png em codigos/static)\n  - Foto do entrevistado com fundo removido (input/foto.*)\n  - Personagem no canto inferior direito\n  - Título em Montserrat Bold, branco + amarelo\n  - Sugestão de título via Gemini com revisão interativa\n\nInput esperado em input\\:\n    foto.png / foto.jpg   foto do entrevistado (opcional)\n\nArquivos fixos em codigos\\static\\:\n    thumb_fundo.png       fundo laranja do canal\n    personagem.png     personagem (fundo transparente ou não)\n    Montserrat-Bold.ttf   fonte\n\nOutput gerado em output\\:\n    [nome]_thumb.png\n\nRequisitos:\n    pip install pillow rembg\n=============================================================\n'

import os
import re
import sys
from pathlib import Path

from validador import (
    DIR_INPUT, DIR_OUTPUT, DIR_CONFIG, RAIZ,
    get_key, validar_modulos, validar_pasta_output,
)

# =============================================================
#  CAMINHOS FIXOS
# =============================================================

DIR_STATIC   = DIR_INPUT / "_static"
FUNDO_PATH   = DIR_STATIC / "thumb_fundo.png"
PERSONAGEM_PATH  = DIR_STATIC / "personagem.png"
FONT_PATH    = DIR_STATIC / "Montserrat-Bold.ttf"

# =============================================================
#  CONFIG DE LAYOUT
# =============================================================

THUMB_W = 1280
THUMB_H = 720

# Personagem — canto inferior direito
PERSONAGEM_ALTURA      = 480          # altura da Personagem em pixels
PERSONAGEM_MARGIN_X    = 20           # margem da borda direita
PERSONAGEM_MARGIN_Y    = 10           # margem da borda inferior

# Foto do entrevistado — centro-esquerda
FOTO_ALTURA        = 620          # altura da foto recortada
FOTO_X             = 360          # posição X do centro da foto
FOTO_Y_BOTTOM      = THUMB_H - 10 # ancora na base

# Área de texto — esquerda
TEXTO_X            = 40           # margem esquerda do título
TEXTO_Y_START      = 60           # começa aqui verticalmente
TEXTO_MAX_W        = 580          # largura máxima do bloco de texto

# Tipografia
FONT_SIZE_TITULO   = 95
FONT_SIZE_SUB      = 52
COR_BRANCO         = (255, 255, 255, 255)
COR_AMARELO        = (255, 210, 0,   255)
COR_SOMBRA         = (0,   0,   0,   180)
SOMBRA_OFFSET      = 4

# Overlay escuro sobre o fundo para destacar o texto
OVERLAY_ALPHA      = 90           # 0=transparente 255=sólido

# =============================================================
#  VALIDAÇÃO
# =============================================================

def validar():
    print("\n  Validando ambiente...\n")
    validar_modulos(["PIL", "rembg"])
    validar_pasta_output()

    erros = []
    if not FUNDO_PATH.exists():
        erros.append(f"Fundo não encontrado: {FUNDO_PATH}")
    if not FONT_PATH.exists():
        erros.append(f"Fonte não encontrada: {FONT_PATH}")

    if erros:
        for e in erros:
            print(f"  ❌ {e}")
        print()
        sys.exit(1)

    print("  ✅ Arquivos fixos encontrados")
    print()

# =============================================================
#  BUSCAR FOTO DO ENTREVISTADO
# =============================================================

def buscar_foto() -> Path | None:
    for nome in ["foto.png", "foto.jpg", "foto.jpeg"]:
        p = DIR_INPUT / nome
        if p.exists():
            return p
    return None

# =============================================================
#  REMOVER FUNDO DA FOTO
# =============================================================

def remover_fundo(foto_path: Path):
    from PIL import Image
    import rembg

    print("  ✂️  Removendo fundo da foto...")
    with open(foto_path, "rb") as f:
        dados = f.read()

    resultado = rembg.remove(dados)

    import io
    img = Image.open(io.BytesIO(resultado)).convert("RGBA")
    print("  ✅ Fundo removido")
    return img

# =============================================================
#  REDIMENSIONAR MANTENDO PROPORÇÃO
# =============================================================

def redimensionar(img, altura_alvo: int):
    from PIL import Image
    ratio = altura_alvo / img.height
    nova_w = int(img.width * ratio)
    return img.resize((nova_w, altura_alvo), Image.LANCZOS)

# =============================================================
#  WRAP DE TEXTO
# =============================================================

def quebrar_texto(texto: str, font, max_w: int, draw) -> list[str]:
    palavras = texto.split()
    linhas = []
    linha_atual = ""

    for palavra in palavras:
        teste = (linha_atual + " " + palavra).strip()
        bbox = draw.textbbox((0, 0), teste, font=font)
        largura = bbox[2] - bbox[0]
        if largura <= max_w:
            linha_atual = teste
        else:
            if linha_atual:
                linhas.append(linha_atual)
            linha_atual = palavra

    if linha_atual:
        linhas.append(linha_atual)

    return linhas

# =============================================================
#  DESENHAR TEXTO COM SOMBRA
# =============================================================

def desenhar_linha(draw, x, y, texto, font, cor, sombra=True):
    if sombra:
        draw.text(
            (x + SOMBRA_OFFSET, y + SOMBRA_OFFSET),
            texto, font=font, fill=COR_SOMBRA
        )
    draw.text((x, y), texto, font=font, fill=cor)

# =============================================================
#  SUGESTÃO DE TÍTULO VIA GEMINI
# =============================================================

def sugerir_titulo(contexto: str) -> dict:
    from google import genai
    print("  🤖 Gemini sugerindo título para thumbnail...")

    client = genai.Client(api_key=get_key("gemini", "api_key"))

    resposta = client.models.generate_content(model="gemini-2.5-flash", contents=f"""
Você é especialista em thumbnails de YouTube para conteúdo audiovisual.
Com base no contexto abaixo, sugira um título para thumbnail impactante.

Regras:
- LINHA1: palavra(s) de impacto, máximo 3 palavras, tudo maiúsculo
- LINHA2: complemento direto, máximo 4 palavras, tudo maiúsculo
- SUBTITULO: frase curta explicativa, máximo 6 palavras, capitalizada normalmente

Retorne APENAS neste formato, sem explicações:
LINHA1: ...
LINHA2: ...
SUBTITULO: ...

Contexto:
{contexto}
""").text.strip()

    resultado = {"linha1": "", "linha2": "", "subtitulo": ""}
    for linha in resposta.splitlines():
        if linha.startswith("LINHA1:"):    resultado["linha1"]    = linha.replace("LINHA1:", "").strip()
        elif linha.startswith("LINHA2:"): resultado["linha2"]    = linha.replace("LINHA2:", "").strip()
        elif linha.startswith("SUBTITULO:"): resultado["subtitulo"] = linha.replace("SUBTITULO:", "").strip()

    return resultado


def revisar_titulo(meta: dict, contexto: str) -> dict:
    from google import genai

    while True:
        print("\n  " + "=" * 53)
        print("  TÍTULO DA THUMBNAIL")
        print("  " + "=" * 53)
        print(f"\n  [1] Linha 1  : {meta['linha1']}")
        print(f"  [2] Linha 2  : {meta['linha2']}")
        print(f"  [3] Subtítulo: {meta['subtitulo']}")
        print("\n  " + "─" * 53)
        print("  Enter = confirmar")
        print("  1 / 2 / 3 = editar campo")
        print("  R = nova sugestão do Gemini")
        print("  " + "─" * 53)

        op = input("  Opção: ").strip().upper()

        if op == "":
            break
        elif op == "1":
            novo = input("  Nova linha 1 (Enter = manter): ").strip().upper()
            if novo: meta["linha1"] = novo
        elif op == "2":
            novo = input("  Nova linha 2 (Enter = manter): ").strip().upper()
            if novo: meta["linha2"] = novo
        elif op == "3":
            novo = input("  Novo subtítulo (Enter = manter): ").strip()
            if novo: meta["subtitulo"] = novo
        elif op == "R":
            print("  🤖 Gerando nova sugestão...")
            meta = sugerir_titulo(contexto)
        else:
            print("  ⚠️  Opção inválida.")

    return meta

# =============================================================
#  MONTAR THUMBNAIL
# =============================================================

def montar_thumbnail(meta: dict, foto_path: Path | None, nome_base: str) -> str:
    from PIL import Image, ImageDraw, ImageFont, ImageFilter

    print("\n  🎨 Montando thumbnail...")

    # ── Fundo ─────────────────────────────────────────────────
    fundo = Image.open(FUNDO_PATH).convert("RGBA")
    fundo = fundo.resize((THUMB_W, THUMB_H), Image.LANCZOS)

    # Overlay escuro no lado esquerdo para destacar o texto
    overlay = Image.new("RGBA", (THUMB_W, THUMB_H), (0, 0, 0, 0))
    grad_draw = ImageDraw.Draw(overlay)
    for x in range(THUMB_W // 2 + 100):
        alpha = int(OVERLAY_ALPHA * (1 - x / (THUMB_W // 2 + 100)))
        grad_draw.line([(x, 0), (x, THUMB_H)], fill=(0, 0, 0, alpha))
    fundo = Image.alpha_composite(fundo, overlay)

    canvas = fundo.copy()

    # ── Foto do entrevistado ───────────────────────────────────
    if foto_path:
        foto_rgba = remover_fundo(foto_path)
        foto_rgba = redimensionar(foto_rgba, FOTO_ALTURA)
        foto_x = FOTO_X - foto_rgba.width // 2
        foto_y = FOTO_Y_BOTTOM - foto_rgba.height
        canvas.paste(foto_rgba, (foto_x, foto_y), foto_rgba)
        print("  ✅ Foto posicionada")
    else:
        print("  ℹ️  Sem foto — thumbnail só com texto e Personagem")

    # ── Personagem — canto inferior direito ────────────────
    if PERSONAGEM_PATH.exists():
        personagem = Image.open(PERSONAGEM_PATH).convert("RGBA")
        personagem = redimensionar(personagem, PERSONAGEM_ALTURA)
        personagem_x = THUMB_W - personagem.width - PERSONAGEM_MARGIN_X
        personagem_y = THUMB_H - personagem.height - PERSONAGEM_MARGIN_Y
        canvas.paste(personagem, (personagem_x, personagem_y), personagem)
        print("  ✅ Personagem posicionada")

    # ── Texto ─────────────────────────────────────────────────
    draw = ImageDraw.Draw(canvas)

    font_grande = ImageFont.truetype(str(FONT_PATH), FONT_SIZE_TITULO)
    font_sub    = ImageFont.truetype(str(FONT_PATH), FONT_SIZE_SUB)

    y = TEXTO_Y_START

    # Linha 1 — branco
    if meta["linha1"]:
        bbox = draw.textbbox((0, 0), meta["linha1"], font=font_grande)
        h = bbox[3] - bbox[1]
        desenhar_linha(draw, TEXTO_X, y, meta["linha1"], font_grande, COR_BRANCO)
        y += h + 8

    # Linha 2 — amarelo
    if meta["linha2"]:
        bbox = draw.textbbox((0, 0), meta["linha2"], font=font_grande)
        h = bbox[3] - bbox[1]
        desenhar_linha(draw, TEXTO_X, y, meta["linha2"], font_grande, COR_AMARELO)
        y += h + 20

    # Subtítulo — branco menor
    if meta["subtitulo"]:
        linhas_sub = quebrar_texto(meta["subtitulo"], font_sub, TEXTO_MAX_W, draw)
        for linha in linhas_sub:
            bbox = draw.textbbox((0, 0), linha, font=font_sub)
            h = bbox[3] - bbox[1]
            desenhar_linha(draw, TEXTO_X, y, linha, font_sub, COR_BRANCO)
            y += h + 6

    print("  ✅ Texto renderizado")

    # ── Salvar ────────────────────────────────────────────────
    saida = str(DIR_OUTPUT / f"{nome_base}_thumb.png")
    canvas_rgb = canvas.convert("RGB")
    canvas_rgb.save(saida, "PNG", quality=95)
    print(f"  ✅ Thumbnail salva: {Path(saida).name}")
    return saida

# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  GERAR THUMBNAIL — PYTHONFAZ MEDIA")
    print("=" * 55)

    validar()

    # Nome base — usa o mesmo padrão do pipeline
    nome_base = input("  Nome base do arquivo (ex: entrevista_tecnologia): ").strip()
    nome_base = re.sub(r"[^a-z0-9_]", "_", nome_base.lower())
    nome_base = re.sub(r"_+", "_", nome_base).strip("_") or "thumb"

    # Contexto para o Gemini
    print("\n  Contexto do vídeo para o Gemini gerar o título:")
    print("  (pode ser o título do YouTube, tema ou palavras-chave)")
    contexto = input("  > ").strip()
    if not contexto:
        contexto = nome_base.replace("_", " ")

    # Foto do entrevistado
    foto_path = buscar_foto()
    if foto_path:
        print(f"  ✅ Foto encontrada: {foto_path.name}")
    else:
        print("  ℹ️  Nenhuma foto encontrada em input\\ (foto.png/jpg)")
        print("       Thumbnail será gerada sem foto do entrevistado")

    # Gemini sugere título
    meta = sugerir_titulo(contexto)
    meta = revisar_titulo(meta, contexto)

    # Monta thumbnail
    saida = montar_thumbnail(meta, foto_path, nome_base)

    # Abre para visualização
    os.startfile(saida)
    print("\n" + "=" * 55)
    print("  ✅ Pronto!")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
