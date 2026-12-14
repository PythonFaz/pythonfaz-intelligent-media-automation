'\n=============================================================\n  PYTHONFAZ MEDIA — MENU PRINCIPAL\n=============================================================\nExecute este arquivo para acessar todos os módulos:\n\n    python main.py\n\nEstrutura esperada:\n    project-root/\n    ├── input\\          ← coloque aqui o material do vídeo atual\n    ├── output\\         ← resultado pronto para up1load\n    ├── codigos    │   ├── config    │   │   ├── keys.json\n    │   │   ├── client_secrets.json\n    │   │   ├── token.json\n    │   │   └── token_upload.json\n    │   └── fonts    │       └── Montserrat-Bold.ttf\n    └── main.py         ← este arquivo\n=============================================================\n'

import os
import sys
import subprocess
from pathlib import Path

# Garante que os scripts da mesma pasta são importáveis
DIR_CODIGOS = Path(__file__).parent
sys.path.insert(0, str(DIR_CODIGOS))

RAIZ      = Path(str(Path(__file__).resolve().parent))
DIR_INPUT  = RAIZ / "input"
DIR_OUTPUT = RAIZ / "output"

# =============================================================
#  HELPERS
# =============================================================

def cabecalho():
    os.system("cls" if os.name == "nt" else "clear")
    print("\n" + "=" * 55)
    print("  PYTHONFAZ MEDIA")
    print("=" * 55)
    input_count  = len(list(DIR_INPUT.glob("*")))  if DIR_INPUT.exists()  else 0
    output_count = len(list(DIR_OUTPUT.glob("*"))) if DIR_OUTPUT.exists() else 0
    print(f"  📥 input\\   → {input_count} arquivo(s)")
    print(f"  📤 output\\  → {output_count} arquivo(s)")
    print("=" * 55)


def rodar(script: str):
    """Executa um script Python na mesma pasta do main.py."""
    caminho = Path(__file__).parent / script
    if not caminho.exists():
        print(f"\n  ❌ Script não encontrado: {script}")
        input("\n  Enter para voltar...")
        return
    subprocess.run([sys.executable, str(caminho)])
    input("\n  Enter para voltar ao menu...")


# Descrição dos inputs necessários por módulo
BRIEFING = {
    "produzir_audio.py": {
        "descricao": "Gera MP3 narrado pelo apresentador via ElevenLabs + metadados YouTube",
        "input": [
            "input.docx   → texto a narrar (obrigatório)",
        ],
        "output": [
            "[nome].mp3",
            "[nome]_youtube.txt",
            "[nome]_roteiro.txt",
        ],
    },
    "legendas_shorts.py": {
        "descricao": "Converte MP4/MP3 para Short 9:16 com legendas karaokê",
        "input": [
            "*.mp4 ou *.mp3   → vídeo ou áudio a legendar (obrigatório)",
        ],
        "output": [
            "[nome]_short.mp4",
            "[nome].ass",
            "[nome]_youtube.txt",
        ],
    },
    "legendas_longos.py": {
        "descricao": "Queima legendas karaokê em MP4 sem alterar proporção",
        "input": [
            "*.mp4   → vídeo a legendar (obrigatório)",
        ],
        "output": [
            "[nome]_legendado.mp4",
            "[nome].ass",
            "[nome]_youtube.txt",
        ],
    },
    "transcrever.py": {
        "descricao": "Transcreve áudio/vídeo para texto com Whisper",
        "input": [
            "*.mp4, *.mp3 ou *.wav   → arquivo a transcrever (obrigatório)",
        ],
        "output": [
            "[nome]_transcricao.txt",
        ],
    },
    "shorts_direto.py": {
        "descricao": "Queima legendas de UM Short e sobe direto pro canal — só pergunta qual arquivo",
        "input": [
            "*.mp4 ou *.mp3   → vídeo/áudio a processar (obrigatório)",
        ],
        "output": [
            "[nome]_short.mp4",
            "[nome].ass",
            "[nome]_youtube.txt",
            "Vídeo publicado no YouTube (privado, sem playlist)",
        ],
    },
    "shorts_thumb_direto.py": {
        "descricao": "Shorts com thumb: usa imagens (1.png, 2.png... ou thumb.png) como fundo em slideshow, legenda karaokê, título lido da imagem via Gemini e sobe direto pro canal",
        "input": [
            "*.mp4 ou *.mp3       → narração já pronta (obrigatório)",
            "1.png, 2.png, ...    → imagens do fundo em sequência (opcional)",
            "  OU thumb.png       → uma única imagem de fundo (opcional, se não houver numeradas)",
        ],
        "output": [
            "[nome]_short.mp4",
            "[nome].ass",
            "[nome]_youtube.txt",
            "Vídeo publicado no YouTube (privado, sem playlist)",
        ],
    },
    "modo_rapido.py": {
        "descricao": "Fluxo automático SEM pausas: usa o arquivo do input\\, sem imagens, sem revisão de metadados, texto original, e sobe direto pro YouTube como privado (sem playlist)",
        "input": [
            "input.docx  OU  *.mp4 / *.mp3   → o que já estiver em input\\ (obrigatório)",
        ],
        "output": [
            "[nome]_short.mp4  ou  [nome]_legendado.mp4",
            "[nome]_youtube.txt",
            "Vídeo publicado no YouTube (privado, sem playlist)",
        ],
    },
    "gerar_video_promocional.py": {
        "descricao": "Vídeo promocional: imagem estática de referência + narração, legenda queimada, sobe direto pro canal (lote, sem pausas)",
        "input": [
            "<nome>.png ou <nome>.jpg   → arte promocional, já pronta (obrigatório)",
            "<nome>.mp3                 → narração sobre o conteúdo (obrigatório)",
            "  (o <nome> dos dois arquivos precisa ser IGUAL, ex: kim_kataguiri.png + kim_kataguiri.mp3)",
            "<nome>.txt                 → roteiro usado na fala (opcional, melhora os metadados)",
            "  Processa TODOS os pares encontrados em input\\ de uma vez",
        ],
        "output": [
            "<nome>_promocional.mp4   (com legenda queimada)",
            "<nome>.ass            (legenda gerada, fica salva)",
            "<nome>_youtube.txt",
            "Vídeo publicado no YouTube (privado, sem playlist)",
        ],
    },
    "pipeline_completo.py": {
        "descricao": "Fluxo completo: texto → áudio → vídeo → upload YouTube",
        "input": [
            "input.docx     → texto a narrar (obrigatório)",
            "apresentador.png      → imagem do apresentador (opcional)",
            "1.png / 2.png  → imagens de apoio B-roll (opcional, até 3)",
        ],
        "output": [
            "[nome].mp3",
            "[nome].mp4",
            "[nome].ass",
            "[nome]_youtube.txt",
        ],
    },
    "recortar_arquivo.py": {
        "descricao": "Recorta trecho de um MP4 já baixado em input\\ — pergunta início/fim e valida antes de rodar",
        "input": [
            "*.mp4   → vídeo já baixado, único arquivo na pasta (obrigatório)",
        ],
        "output": [
            "[nome]_trecho.mp4",
        ],
    },
    "recortar_temas.py": {
        "descricao": "Recorta varios trechos por tema de um MP4 local e junta cada tema num video só, com espaço para transição entre os trechos",
        "input": [
            "*.mp4               → vídeo já baixado, único arquivo na pasta (obrigatório)",
            "recortar_temas.txt  → temas + trechos, nome fixo (obrigatório)",
            "  formato:",
            "  Tema Tecnologia:",
            "  inicio: 00:15:07 fim: 00:22:35",
            "  inicio: 00:25:13 fim: 00:28:10",
            "",
            "  Tema Flavio:",
            "  inicio: 00:10:00 fim: 00:12:00",
        ],
        "output": [
            "[Tema]_recorte.mp4   (um arquivo por tema, com espaço vazio entre trechos p/ transição)",
            "[Tema]_youtube.txt   (sugestões de título + hashtags para colar no YouTube)",
        ],
    },
    "recortar_simples.py": {
        "descricao": "Recorta trecho do YouTube e transcreve — sem menus ou Gemini",
        "input": [
            "recortar.txt  → link + minutagem (obrigatório)",
            "  formato:",
            "  url: https://youtube.com/watch?v=XXXX",
            "  inicio: 02:30",
            "  fim: 45:00",
        ],
        "output": [
            "[titulo]_trecho.mp4",
            "[titulo]_transcricao.txt  (com timestamps)",
        ],
    },
    "analisar_cortes_sem_gerar.py": {
        "descricao": "Analisa video e sugere melhores momentos para corte (sem recortar)",
        "input": [
            "recortar.txt  → URL + inicio + fim (YouTube)",
            "  OU",
            "*.mp4         → video local",
        ],
        "output": [
            "[nome]_cortes.docx   relatorio com titulo, resumo, minutagem e descricao",
        ],
    },
    "recortar_entrevista.py": {
        "descricao": "Baixa vídeo do YouTube, recorta trecho e extrai Q&A em Word",
        "input": [
            "recortar.txt   → link + minutagem (obrigatório)",
            "  formato:",
            "  url: https://youtube.com/watch?v=XXXX",
            "  inicio: 02:30",
            "  fim: 45:00",
        ],
        "output": [
            "[nome]_trecho.mp4",
            "[nome]_entrevista.docx",
            "[nome]_par_NN.mp4   (clipes individuais, se solicitado)",
        ],
    },
    "gerar_thumbnail.py": {
        "descricao": "Gera thumbnail 1280x720 com fundo, foto recortada e Personagem",
        "input": [
            "foto.png / foto.jpg   → foto do entrevistado (opcional)",
            "_static/thumb_fundo.png    → fundo do canal (fixo)",
            "_static/personagem.png  → personagem (fixo)",
            "_static/Montserrat--Bold.ttf → fonte (fixo)",
        ],
        "output": [
            "[nome]_thumb.png",
        ],
    },
    "preencher_9x16.py": {
        "descricao": "Converte MP4 externo (Camtasia, editado à mão, etc.) para 1080x1920 preenchendo a tela — sem tarja preta",
        "input": [
            "*.mp4   → vídeo em qualquer proporção (obrigatório)",
        ],
        "output": [
            "[nome]_vertical.mp4",
        ],
    },
    "comprimir_video.py": {
        "descricao": "Comprime MP4 para o menor tamanho possível (envio WhatsApp)",
        "input": [
            "*.mp4   → vídeo a comprimir (obrigatório)",
        ],
        "output": [
            "[nome]_whatsapp.mp4",
        ],
    },
    "youtube_upload.py": {
        "descricao": "Faz upload de MP4 para o YouTube como privado",
        "input": [
            "*.mp4              → vídeo a enviar (obrigatório)",
            "[nome]_youtube.txt → metadados gerados (opcional)",
        ],
        "output": [
            "Link do vídeo no YouTube",
        ],
    },
    "youtube_resumo.py": {
        "descricao": "Gera planilha Excel com todos os vídeos do canal + e-mail",
        "input": [
            "Nenhum arquivo necessário em input\\",
            "Requer: client_secrets.json em config",
        ],
        "output": [
            "media_resumo_YYYYMMDD.xlsx",
        ],
    },
    "youtube_analise.py": {
        "descricao": "Analisa métricas do canal com Gemini e gera relatório PDF",
        "input": [
            "Nenhum arquivo necessário em input\\",
            "Requer: client_secrets.json em config",
        ],
        "output": [
            "analise_ia_YYYYMMDD_HHMM.pdf",
        ],
    },
}


def mostrar_briefing(script: str) -> bool:
    """Exibe o briefing do módulo e pede confirmação. Retorna False se cancelado."""
    info = BRIEFING.get(script)
    if not info:
        return True

    print("\n" + "=" * 55)
    print(f"  {info['descricao']}")
    print("=" * 55)
    print("\n  📥 INPUT necessário em input\\:\n")
    for item in info["input"]:
        print(f"     {item}")
    print("\n  📤 OUTPUT gerado em output\\:\n")
    for item in info["output"]:
        print(f"     {item}")
    print("\n" + "─" * 55)

    op = input("  Continuar? (Enter = sim / N = cancelar): ").strip().upper()
    return op != "N"


def limpar_input():
    'Apaga todos os arquivos da pasta input\\.'
    if DIR_INPUT.is_symlink():
        raise ValueError("Pasta input não pode ser link simbólico")
    arquivos = list(DIR_INPUT.glob("*"))
    if not arquivos:
        print("  ℹ️  Pasta input\\ já está vazia.")
        return
    print(f"\n  ⚠️  Isso vai apagar {len(arquivos)} arquivo(s) de input\\.")
    confirma = input("  Confirmar? (s/n): ").strip().lower()
    if confirma == "s":
        for f in arquivos:
            if f.is_file():
                f.unlink()
        print("  ✅ input\\ limpa.")
    else:
        print("  Cancelado.")


def limpar_output():
    'Apaga todos os arquivos da pasta output\\.'
    if DIR_OUTPUT.is_symlink():
        raise ValueError("Pasta output não pode ser link simbólico")
    arquivos = list(DIR_OUTPUT.glob("*"))
    if not arquivos:
        print("  ℹ️  Pasta output\\ já está vazia.")
        return
    print(f"\n  ⚠️  Isso vai apagar {len(arquivos)} arquivo(s) de output\\.")
    confirma = input("  Confirmar? (s/n): ").strip().lower()
    if confirma == "s":
        for f in arquivos:
            if f.is_file():
                f.unlink()
        print("  ✅ output\\ limpa.")
    else:
        print("  Cancelado.")


def abrir_pasta(pasta: Path):
    pasta.mkdir(parents=True, exist_ok=True)
    os.startfile(str(pasta))


# =============================================================
#  MENU
# =============================================================

def main():
    DIR_INPUT.mkdir(parents=True, exist_ok=True)
    DIR_OUTPUT.mkdir(parents=True, exist_ok=True)

    while True:
        cabecalho()
        print()
        print("  ── PRODUÇÃO ─────────────────────────────────")
        print("  [1] Produzir áudio        texto → MP3 (ElevenLabs)")
        print("  [2] Legendas — Shorts     MP4/MP3 → 9:16 com legendas")
        print("  [3] Legendas — Longos     MP4 → legendas sem recorte")
        print("  [4] Transcrever           MP4/MP3 → .txt")
        print("  [5] Pipeline completo     texto → vídeo → upload")
        print("  [D] Shorts direto        queima legendas + sobe pro canal (só pergunta o arquivo)")
        print("  [H] Shorts c/ thumb      imagens (1.png... ou thumb.png) como fundo + legenda + sobe pro canal")
        print()
        print("  [M] Modo Rápido          sem pausas: usa o que tiver no input\\ e sobe direto")
        print("  [S] Vídeo promocional     imagem de referência + narração + legenda, sobe em lote")
        print()
        print("  [9] Recortar entrevista  YouTube → recorte + Q&A + clipes")
        print("  [E] Entrevista → Shorts (Q&A + upload)")
        print("  [Q] Testar entrevista → Shorts (primeiro, sem upload)")
        print("  [V] Finalizar shorts com vinheta")
        print("  [R] Recortar simples     YouTube → só recorte + transcrição")
        print("  [F] Recortar arquivo     MP4 local → só recorte (pergunta início/fim)")
        print("  [G] Recortar por tema    MP4 local + temas.txt → 1 vídeo por tema c/ espaço p/ transição")
        print("  [Z] Analisar cortes      YouTube/MP4 → sugestoes de corte + Word")
        print("  [T] Gerar thumbnail      fundo + foto + Personagem + título")
        print("  [I] Thumbnail IA com fotos")
        print("  [C] Comprimir vídeo      MP4 → menor possível para WhatsApp")
        print("  [P] Preencher 9:16       MP4 externo (Camtasia etc.) → 1080x1920 sem tarja preta")
        print()
        print("  ── CANAL ────────────────────────────────────")
        print("  [6] Upload YouTube        MP4 → YouTube")
        print("  [7] Resumo do canal       planilha + e-mail")
        print("  [8] Análise IA            relatório PDF com Gemini")
        print()
        print("  ── PASTAS ───────────────────────────────────")
        print("  [A] Abrir input\\")
        print("  [B] Abrir output\\")
        print("  [L] Limpar input\\")
        print("  [K] Limpar output\\")
        print()
        print("  [X] Limpar cache de entrevistas")
        print("  [0] Sair")
        print("=" * 55)

        op = input("  Opção: ").strip().upper()

        if   op == "1":
            if mostrar_briefing("produzir_audio.py"):      rodar("produzir_audio.py")
        elif op == "2":
            if mostrar_briefing("legendas_shorts.py"):     rodar("legendas_shorts.py")
        elif op == "3":
            if mostrar_briefing("legendas_longos.py"):     rodar("legendas_longos.py")
        elif op == "4":
            if mostrar_briefing("transcrever.py"):         rodar("transcrever.py")
        elif op == "5":
            if mostrar_briefing("pipeline_completo.py"):   rodar("pipeline_completo.py")
        elif op == "D":
            if mostrar_briefing("shorts_direto.py"):       rodar("shorts_direto.py")
        elif op == "H":
            if mostrar_briefing("shorts_thumb_direto.py"): rodar("shorts_thumb_direto.py")
        elif op == "M":
            if mostrar_briefing("modo_rapido.py"):         rodar("modo_rapido.py")
        elif op == "S":
            if mostrar_briefing("gerar_video_promocional.py"): rodar("gerar_video_promocional.py")
        elif op == "6":
            if mostrar_briefing("youtube_upload.py"):      rodar("youtube_upload.py")
        elif op == "7":
            if mostrar_briefing("youtube_resumo.py"):      rodar("youtube_resumo.py")
        elif op == "8":
            if mostrar_briefing("youtube_analise.py"):     rodar("youtube_analise.py")
        elif op == "9":
            if mostrar_briefing("recortar_entrevista.py"): rodar("recortar_entrevista.py")
        elif op in {"E", "Q", "V", "I", "X"}:
            import portfolio_tools as PT
            try:
                {"E": lambda: PT.entrevista_shorts(False), "Q": lambda: PT.entrevista_shorts(True), "V": PT.finalizar_shorts, "I": PT.thumb_ia, "X": PT.limpar_cache}[op]()
            except (Exception, SystemExit) as exc:
                print(f"Operação interrompida: {exc}")
            input("Enter para voltar...")
        elif op == "R":
            if mostrar_briefing("recortar_simples.py"): rodar("recortar_simples.py")
        elif op == "F":
            if mostrar_briefing("recortar_arquivo.py"): rodar("recortar_arquivo.py")
        elif op == "G":
            if mostrar_briefing("recortar_temas.py"): rodar("recortar_temas.py")
        elif op == "Z":
            if mostrar_briefing("analisar_cortes_sem_gerar.py"): rodar("analisar_cortes_sem_gerar.py")
        elif op == "T":
            if mostrar_briefing("gerar_thumbnail.py"):     rodar("gerar_thumbnail.py")
        elif op == "C":
            if mostrar_briefing("comprimir_video.py"):     rodar("comprimir_video.py")
        elif op == "P":
            if mostrar_briefing("preencher_9x16.py"):      rodar("preencher_9x16.py")
        elif op == "A": abrir_pasta(DIR_INPUT)
        elif op == "B": abrir_pasta(DIR_OUTPUT)
        elif op == "L":
            limpar_input()
            input("\n  Enter para continuar...")
        elif op == "K":
            limpar_output()
            input("\n  Enter para continuar...")
        elif op == "0":
            print("\n  Até mais!\n")
            break
        else:
            print("  ⚠️  Opção inválida.")
            input("  Enter para continuar...")


if __name__ == "__main__":
    main()
