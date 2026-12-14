"""
=============================================================
  VALIDADOR — PYTHONFAZ MEDIA
=============================================================
Módulo importado por todos os scripts.
Valida dependências antes de qualquer execução.
=============================================================
"""

import os
import sys
import json
import shutil
import importlib
from pathlib import Path

# =============================================================
#  CAMINHOS BASE
# =============================================================

RAIZ          = Path(str(Path(__file__).resolve().parent))
DIR_INPUT     = RAIZ / "input"
DIR_OUTPUT    = RAIZ / "output"
DIR_CONFIG    = RAIZ / "config"
DIR_FONTS     = RAIZ / "fonts"

KEYS_FILE         = DIR_CONFIG / "keys.json"
CLIENT_SECRETS    = DIR_CONFIG / "client_secrets.json"
TOKEN_ANALISE     = DIR_CONFIG / "token.json"
TOKEN_UPLOAD      = DIR_CONFIG / "token_upload.json"
FONT_PRINCIPAL    = DIR_FONTS  / "Montserrat-Bold.ttf"

# =============================================================
#  CARREGAR KEYS
# =============================================================

def carregar_keys() -> dict:
    """Lê e retorna o conteúdo de keys.json."""
    dados = {}
    if KEYS_FILE.exists():
        with open(KEYS_FILE, encoding="utf-8") as f:
            dados = json.load(f)
    for secao, chave, env in [("gemini", "api_key", "GEMINI_API_KEY"), ("elevenlabs", "api_key", "ELEVENLABS_API_KEY"), ("elevenlabs", "voice_id", "ELEVENLABS_VOICE_ID"), ("openai", "api_key", "OPENAI_API_KEY")]:
        if os.getenv(env): dados.setdefault(secao, {})[chave] = os.environ[env]
    return dados


def get_key(*caminho: str) -> str:
    """
    Retorna uma chave do keys.json pelo caminho de chaves.
    Ex: get_key("elevenlabs", "api_key")
    """
    dados = carregar_keys()
    valor = dados
    for k in caminho:
        valor = valor.get(k, "")
    if not valor or "SUA_CHAVE" in str(valor):
        _falhar(f"Chave '{' > '.join(caminho)}' não configurada em keys.json")
    return valor


# =============================================================
#  FUNÇÕES DE VALIDAÇÃO
# =============================================================

def _ok(msg: str):
    print(f"  ✅ {msg}")

def _aviso(msg: str):
    print(f"  ⚠️  {msg}")

def _falhar(msg: str):
    print(f"\n  ❌ ERRO: {msg}")
    print("  Pipeline abortado.\n")
    sys.exit(1)


def validar_ffmpeg():
    """Verifica se FFmpeg está disponível no PATH."""
    if shutil.which("ffmpeg") is None:
        _falhar("FFmpeg não encontrado no PATH.\n"
                "   Instale em: https://ffmpeg.org/download.html")
    _ok("FFmpeg encontrado")


def validar_pasta_input(extensoes: list[str] = None):
    '\n    Verifica se há arquivos na pasta input\\.\n    Se extensoes for informado, verifica se há pelo menos um arquivo com aquelas extensões.\n    '
    DIR_INPUT.mkdir(parents=True, exist_ok=True)

    if extensoes:
        encontrados = []
        for ext in extensoes:
            encontrados += list(DIR_INPUT.glob(f"*.{ext}"))
        if not encontrados:
            exts = ", ".join(f".{e}" for e in extensoes)
            _falhar(f"Nenhum arquivo {exts} encontrado em:\n   {DIR_INPUT}")
        _ok(f"{len(encontrados)} arquivo(s) em input\\ ({', '.join(f.name for f in encontrados[:3])})")
    else:
        arquivos = [f for f in DIR_INPUT.iterdir() if f.is_file()]
        if not arquivos:
            _falhar(f"Pasta input\\ está vazia:\n   {DIR_INPUT}")
        _ok(f"{len(arquivos)} arquivo(s) em input\\")


def validar_arquivo_input(nome: str):
    'Verifica se um arquivo específico existe em input\\.'
    caminho = DIR_INPUT / nome
    if not caminho.exists():
        _falhar(f"Arquivo não encontrado em input\\:\n   {nome}")
    _ok(f"Arquivo encontrado: {nome}")
    return caminho


def validar_key(secao: str, chave: str):
    """Verifica se uma key está configurada no keys.json."""
    dados = carregar_keys()
    valor = dados.get(secao, {}).get(chave, "")
    if not valor or "SUA_CHAVE" in str(valor):
        _falhar(f"Chave '{secao} > {chave}' não configurada em:\n   {KEYS_FILE}")
    _ok(f"Key '{secao} > {chave}' configurada")


def validar_arquivo_config(nome_arquivo: str):
    """Verifica se um arquivo de config (ex: client_secrets.json) existe."""
    caminho = DIR_CONFIG / nome_arquivo
    if not caminho.exists():
        _falhar(f"Arquivo de config não encontrado:\n   {caminho}")
    _ok(f"Config encontrado: {nome_arquivo}")
    return caminho


def validar_fonte():
    """Verifica se a fonte Montserrat-Bold.ttf existe."""
    if not FONT_PRINCIPAL.exists():
        _falhar(f"Fonte não encontrada:\n   {FONT_PRINCIPAL}")
    _ok(f"Fonte encontrada: {FONT_PRINCIPAL.name}")


def validar_modulos(modulos: list[str]):
    """Verifica se os módulos Python necessários estão instalados."""
    faltando = []
    for mod in modulos:
        try:
            importlib.import_module(mod)
        except ImportError:
            faltando.append(mod)
    if faltando:
        _falhar(
            f"Módulos Python não instalados: {', '.join(faltando)}\n"
            f"   Rode: pip install {' '.join(faltando)}"
        )
    _ok(f"Módulos Python ok: {', '.join(modulos)}")


def validar_pasta_output():
    'Garante que a pasta output\\ existe.'
    DIR_OUTPUT.mkdir(parents=True, exist_ok=True)
    _ok(f"Pasta output\\ pronta")


# =============================================================
#  CONJUNTOS PRÉ-MONTADOS POR MÓDULO
# =============================================================

def validar_para_audio():
    """Validações necessárias para produzir_audio.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_arquivo_input("input.docx")
    validar_key("elevenlabs", "api_key")
    validar_key("gemini", "api_key")
    validar_modulos(["elevenlabs", "google.genai", "docx"])
    validar_pasta_output()
    print()


def validar_para_legendas_shorts():
    """Validações necessárias para legendas_shorts.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4", "mp3"])
    validar_fonte()
    validar_ffmpeg()
    validar_modulos(["whisper"])
    validar_pasta_output()
    print()


def validar_para_legendas_longos():
    """Validações necessárias para legendas_longos.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4"])
    validar_fonte()
    validar_ffmpeg()
    validar_modulos(["whisper"])
    validar_pasta_output()
    print()


def validar_para_transcrever():
    """Validações necessárias para transcrever.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4", "mp3", "wav"])
    validar_ffmpeg()
    validar_modulos(["whisper"])
    validar_pasta_output()
    print()


def validar_para_pipeline_completo():
    """Validações necessárias para pipeline_completo.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_arquivo_input("input.docx")
    validar_key("elevenlabs", "api_key")
    validar_key("gemini", "api_key")
    validar_fonte()
    validar_ffmpeg()
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["whisper", "elevenlabs", "google.genai", "docx",
                     "googleapiclient", "google_auth_oauthlib"])
    validar_pasta_output()
    print()


def validar_para_shorts_direto():
    """Validações necessárias para shorts_direto.py (legendas + upload direto)"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4", "mp3"])
    validar_fonte()
    validar_ffmpeg()
    validar_key("gemini", "api_key")
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["whisper", "google.genai", "googleapiclient", "google_auth_oauthlib"])
    validar_pasta_output()
    print()


def validar_para_shorts_thumb():
    """Validações necessárias para shorts_thumb_direto.py (legendas + fundo de imagens + upload direto)"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4", "mp3"])
    validar_fonte()
    validar_ffmpeg()
    validar_key("gemini", "api_key")
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["whisper", "google.genai", "googleapiclient", "google_auth_oauthlib"])
    validar_pasta_output()
    print()


def validar_para_upload():
    """Validações necessárias para youtube_upload.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["mp4"])
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["googleapiclient", "google_auth_oauthlib"])
    validar_pasta_output()
    print()


def validar_para_resumo():
    """Validações necessárias para youtube_resumo.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["googleapiclient", "google_auth_oauthlib", "openpyxl"])
    validar_pasta_output()
    print()


def validar_para_analise():
    """Validações necessárias para youtube_analise.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_key("gemini", "api_key")
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["googleapiclient", "google_auth_oauthlib",
                     "google.genai", "reportlab"])
    validar_pasta_output()
    print()


def validar_para_promocional():
    """Validações necessárias para gerar_video_promocional.py"""
    print("\n  🔍 Validando ambiente...\n")
    validar_pasta_input(["png", "jpg", "jpeg", "mp3"])
    validar_fonte()
    validar_ffmpeg()
    validar_key("gemini", "api_key")
    validar_arquivo_config("client_secrets.json")
    validar_modulos(["whisper", "google.genai", "googleapiclient", "google_auth_oauthlib"])
    validar_pasta_output()
    print()
