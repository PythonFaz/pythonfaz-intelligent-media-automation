"""
=============================================================
  PRODUZIR AUDIO - PYTHONFAZ MEDIA
=============================================================
Le input/input.docx, adapta o texto com Gemini e gera o
MP3 narrado pelo apresentador via ElevenLabs.

Input esperado em input:
    input.docx  - texto a narrar

Output gerado em output:
    [tema].mp3
    [tema]_youtube.txt  - titulo, descricao e hashtags
    [tema]_roteiro.txt  - roteiro de edicao
=============================================================
"""

import os
import re
from pathlib import Path

from validador import (
    validar_para_audio,
    get_key, DIR_INPUT, DIR_OUTPUT,
)

# =============================================================
#  CONFIG DE CONTEÚDO
# =============================================================

DURACAO_MAXIMA_SEGUNDOS = 80
CHARS_POR_SEGUNDO       = 14
AUDIO_SPEED             = 1.15 # 1.1 padrão

FALA_OLA       = "Olá pessoal, bem-vindos!"
FALA_DESPEDIDA = "Obrigado por acompanhar."

RODAPE = """\
✅ INSCREVA-SE NO CANAL:


"""

# =============================================================
#  FUNÇÕES
# =============================================================

def ler_docx() -> str:
    from docx import Document
    caminho = DIR_INPUT / "input.docx"
    doc = Document(str(caminho))
    linhas = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    texto = "\n".join(linhas)
    print(f"  ✅ {len(texto)} caracteres lidos de input.docx")
    return texto


def get_gemini_client():
    from google import genai
    return genai.Client(api_key=get_key("gemini", "api_key"))


def gemini_gerar(prompt: str) -> str:
    client = get_gemini_client()
    return client.models.generate_content(model="gemini-2.5-flash", contents=prompt).text.strip()


def gerar_metadados(texto: str) -> dict:
    print("  🤖 Gerando metadados com Gemini...")
    resposta = gemini_gerar(f"""
Você é especialista em SEO para YouTube para conteúdo audiovisual.
Com base na transcrição abaixo de um Short, gere:

1. NOME: nome de arquivo curto (máximo 5 palavras). Apenas letras minúsculas, números e underscores. Máximo 40 caracteres.
2. TÍTULO: curto, direto, impactante. Máximo 60 caracteres. Sem aspas.
3. RESUMO: descrição para o YouTube. 3 a 4 linhas, linguagem jovem e direta. Sem hashtags aqui.
4. HASHTAGS: 8 hashtags relevantes ao contexto. Use termos pertinentes ao conteúdo. Formato: #tag1 #tag2 ...

Retorne APENAS neste formato exato, sem explicações:
NOME: ...
TÍTULO: ...
RESUMO: ...
HASHTAGS: ...

Texto:
{texto}
""")

    meta = {"nome": "apresentador_audio", "titulo": "", "resumo": "", "hashtags": ""}
    for linha in resposta.splitlines():
        if linha.startswith("NOME:"):
            nome = linha.replace("NOME:", "").strip().lower()
            nome = re.sub(r"[^a-z0-9_]", "_", nome)
            nome = re.sub(r"_+", "_", nome).strip("_")[:40]
            meta["nome"] = nome or "apresentador_audio"
        elif linha.startswith("TÍTULO:"):
            meta["titulo"] = linha.replace("TÍTULO:", "").strip()
        elif linha.startswith("RESUMO:"):
            meta["resumo"] = linha.replace("RESUMO:", "").strip()
        elif linha.startswith("HASHTAGS:"):
            meta["hashtags"] = linha.replace("HASHTAGS:", "").strip()

    print(f"  ✅ Nome   : {meta['nome']}")
    print(f"  ✅ Título : {meta['titulo']}")
    return meta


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
            "speed":            AUDIO_SPEED,
            "stability":        0.45,
            "similarity_boost": 0.75,
            "style":            0.3,
        }
    )
    with open(caminho, "wb") as f:
        for chunk in audio:
            f.write(chunk)
    print(f"  ✅ Áudio salvo: {Path(caminho).name}")


def salvar_youtube_txt(meta: dict, nome_base: str):
    conteudo = "\n".join([
        "=" * 55,
        "  METADADOS PARA O YOUTUBE",
        "=" * 55,
        "",
        "📌 TÍTULO SUGERIDO:",
        f"   {meta['titulo']}",
        "",
        "📄 DESCRIÇÃO:",
        f"   {meta['resumo']}",
        "",
        RODAPE,
        "",
        "🏷️  HASHTAGS:",
        f"   {meta['hashtags']}",
        "",
        "=" * 55,
    ])
    caminho = DIR_OUTPUT / f"{nome_base}_youtube.txt"
    caminho.write_text(conteudo, encoding="utf-8")
    print(f"  ✅ Metadados salvos: {caminho.name}")
    print(f"\n  📌 Título   : {meta['titulo']}")
    print(f"  🏷️  Hashtags : {meta['hashtags']}")


def salvar_roteiro(texto_completo: str, nome_base: str):
    linhas = [
        "=" * 55,
        "  ROTEIRO DO SHORT — APRESENTADOR",
        "=" * 55,
        "",
        "📋 ORDEM DE EDIÇÃO:",
        "",
        "  1. Imagem do apresentador (pose padrão ou à sua escolha)",
        "  2. Áudio gerado (.mp3) sincronizado",
        "  3. B-roll: gere imagens no Gemini conforme o tema",
        "  4. Legenda karaokê — rode legendas_shorts.py",
        "",
        "=" * 55,
        "  TEXTO COMPLETO NARRADO",
        "=" * 55,
        "",
        texto_completo,
        "",
        "=" * 55,
        "  DICAS DE EDIÇÃO",
        "=" * 55,
        "",
        "  • apresentador aparece no início e no fim",
        "  • Use transição suave (fade ou slide) entre imagens",
        "  • Resolução: 1080x1920 (9:16)",
        "  • Duração alvo: até 1:20",
        "",
    ]
    caminho = DIR_OUTPUT / f"{nome_base}_roteiro.txt"
    caminho.write_text("\n".join(linhas), encoding="utf-8")
    print(f"  ✅ Roteiro salvo: {caminho.name}")


# =============================================================
#  MAIN
# =============================================================

def main():
    print("\n" + "=" * 55)
    print("  PRODUZIR ÁUDIO — APRESENTADOR")
    print("=" * 55)

    # Valida tudo antes de começar
    validar_para_audio()

    # Lê o docx
    texto_original = ler_docx()

    # Usa o texto original sem alterações
    print("  ✅ Usando texto original.")
    texto_narrado = texto_original

    # Metadados
    meta = gerar_metadados(texto_narrado)
    nome_base = meta["nome"]

    # Monta texto completo
    texto_completo = f"{FALA_OLA}\n{texto_narrado}\n{FALA_DESPEDIDA}"

    # Gera áudio
    caminho_mp3 = str(DIR_OUTPUT / f"{nome_base}.mp3")
    gerar_audio(texto_completo, caminho_mp3)

    # Salva metadados e roteiro
    salvar_youtube_txt(meta, nome_base)
    salvar_roteiro(texto_completo, nome_base)

    # Resumo final
    print("\n" + "=" * 55)
    print("  ✅ PRONTO!")
    print("=" * 55)
    print(f"\n  📁 output\\")
    print(f"     🎙️  {nome_base}.mp3")
    print(f"     📄  {nome_base}_youtube.txt")
    print(f"     📋  {nome_base}_roteiro.txt")
    print("=" * 55 + "\n")

    os.startfile(str(DIR_OUTPUT))


if __name__ == "__main__":
    main()
