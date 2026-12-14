'\n=============================================================\n  SHORTS DIRETO — QUEIMAR LEGENDAS + UPLOAD — PYTHONFAZ MEDIA\n=============================================================\nPega UM MP4/MP3 da pasta input\\, transcreve, converte para 9:16,\nqueima as legendas karaokê e sobe direto para o canal — tudo\nsem pausas para revisão.\n\nÚnico ponto de interação: escolher QUAL arquivo processar\n(se houver mais de um em input\\). Depois disso, roda sozinho\naté o fim, sem mais perguntas.\n\nDefaults deste fluxo:\n    • Arquivo     → você escolhe (1 único arquivo por execução)\n    • Legendas    → geradas direto pelo Whisper, sem abrir p/ revisão\n    • Imagens     → NÃO usa (sem slideshow, sem pergunta)\n    • Metadados   → Gemini gera e usa a 1ª sugestão, sem revisão\n    • Playlist    → nenhuma\n    • Privacidade → PRIVADO (revise e publique no YouTube Studio)\n\nInput esperado em input\\:\n    *.mp4  ou  *.mp3\n\nOutput gerado em output\\:\n    [nome]_short.mp4     ← vídeo 9:16 com legendas queimadas\n    [nome].ass           ← legendas geradas\n    [nome]_youtube.txt   ← metadados usados no upload\n    Vídeo publicado no YouTube (privado, sem playlist)\n\nReaproveita a lógica já existente em legendas_shorts.py\n(transcrição, recorte 9:16, queima) e em modo_rapido.py\n(metadados sem revisão, upload privado sem playlist) —\nnão duplica nada disso aqui.\n=============================================================\n'

from validador import validar_para_shorts_direto, DIR_OUTPUT

import legendas_shorts as LS
import modo_rapido as MR


def main():
    print("\n" + "=" * 55)
    print("  SHORTS DIRETO — legendas + upload, sem pausas")
    print("=" * 55)

    validar_para_shorts_direto()

    # ── Único ponto de interação: qual arquivo processar ──────
    arquivos = LS.listar_arquivos()
    if not arquivos:
        return
    arquivo = LS.selecionar(arquivos)
    print(f"\n  ✅ Processando: {arquivo.name}")
    print("  ▶️  A partir daqui roda sem mais perguntas...\n")

    # 1) Transcreve e gera o .ass (sem abrir pra revisão)
    ass_path = LS.pipeline_gerar_ass(arquivo)
    if not ass_path:
        print("  ❌ Falha ao gerar legendas.")
        return

    # 2) Converte para 9:16 e queima as legendas (sem slideshow de imagens)
    LS.pipeline_queimar(arquivo, ass_path)

    mp4_final = DIR_OUTPUT / f"{arquivo.stem}_short.mp4"
    if not mp4_final.exists():
        print("  ❌ Falha ao gerar o vídeo com legendas queimadas.")
        return

    # 3) Metadados via Gemini — usa a 1ª sugestão, sem revisão
    meta = MR.gerar_metadados_sem_revisao(ass_path, arquivo.stem, LS.extrair_texto_ass)

    # 4) Upload direto — PRIVADO, sem playlist
    MR.fazer_upload_padrao(mp4_final, meta)

    print("\n" + "=" * 55)
    print("  ✅ PRONTO!")
    print("  🔒 Vídeo publicado como PRIVADO — revise e publique")
    print("     quando quiser no YouTube Studio.")
    print("=" * 55 + "\n")


if __name__ == "__main__":
    main()
