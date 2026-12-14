"""Additional portfolio workflows; original archive lacks E/Q/V/I/X."""
import os, shutil, subprocess, tempfile, base64
from pathlib import Path
from validador import DIR_INPUT, DIR_OUTPUT, get_key

def confirmar_upload():
    if input('Autorizar upload deste vídeo PRIVADO ao YouTube? [s/N] ').strip().lower() != 's':
        raise SystemExit('Upload cancelado.')

def entrevista_shorts(teste=False):
    import recortar_entrevista as R
    import legendas_shorts as LS
    R.validar()
    dados=R.ler_input()
    with tempfile.TemporaryDirectory() as tmp:
        full=str(Path(tmp)/'full.mp4'); trecho=str(Path(tmp)/'trecho.mp4')
        R.baixar_video(dados['url'],full)
        R.recortar_video(full,trecho,dados['inicio'],dados['fim'])
        segmentos=R.transcrever(trecho)
        pares=R.extrair_qa(segmentos)
        limite=max((s['end'] for s in segmentos),default=0)
        validos=[]
        for p in pares:
            try:
                a,b=float(p['inicio_s']),float(p['fim_s'])
                if 0 <= a < b <= limite: validos.append((a,b))
            except (KeyError,ValueError,TypeError): continue
        for i,(a,b) in enumerate(validos[:1] if teste else validos,1):
            clip=Path(tmp)/f'{Path(tmp).name}_entrevista_{i:03}.mp4'
            if not R.recortar_par(trecho,str(clip),a,b): continue
            ass=LS.pipeline_gerar_ass(clip)
            if not ass: continue
            LS.pipeline_queimar(clip,ass)
            final=DIR_OUTPUT/f'{clip.stem}_short.mp4'
            if not final.exists(): raise RuntimeError('Short não gerado')
            if not teste:
                import modo_rapido as MR
                meta=MR.gerar_metadados_sem_revisao(ass,clip.stem,LS.extrair_texto_ass)
                MR.fazer_upload_padrao(final,meta)
        print(f'Pares válidos: {len(validos)}; modo teste: {teste}')

def finalizar_shorts():
    vinheta=DIR_INPUT/'vinheta.mp4'
    if not vinheta.is_file(): raise FileNotFoundError(vinheta)
    for p in sorted(DIR_OUTPUT.glob('*_short.mp4')):
        destino=p.with_name(p.stem+'_final.mp4')
        # Normalize both video and audio streams before concatenation.
        filtro='[0:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v0];[1:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30[v1];[0:a]aresample=48000,aformat=channel_layouts=stereo[a0];[1:a]aresample=48000,aformat=channel_layouts=stereo[a1];[v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]'
        subprocess.run(['ffmpeg','-n','-i',str(p),'-i',str(vinheta),'-filter_complex',filtro,'-map','[v]','-map','[a]','-c:v','libx264','-c:a','aac',str(destino)],check=True)

def thumb_ia():
    from openai import OpenAI
    from PIL import Image, ImageOps
    fotos=sorted(p for p in DIR_INPUT.iterdir() if p.suffix.lower() in {'.png','.jpg','.jpeg','.webp'})
    if not fotos: raise ValueError('Adicione imagens de referência em input/')
    prompt=input('Descreva a thumbnail (use apenas imagens autorizadas): ').strip()
    if not prompt: return
    if input('Enviar imagens à API OpenAI (pode gerar custo)? [s/N] ').lower()!='s': return
    from contextlib import ExitStack
    with ExitStack() as stack:
        arquivos=[stack.enter_context(p.open('rb')) for p in fotos]
        result=OpenAI(api_key=get_key('openai','api_key')).images.edit(model='gpt-image-1',image=arquivos,prompt=prompt,size='1024x1536')
    import io
    img=Image.open(io.BytesIO(base64.b64decode(result.data[0].b64_json)))
    ImageOps.fit(img,(1080,1920)).save(DIR_OUTPUT/'thumb_ia.png')

def limpar_cache():
    p=DIR_INPUT/'_cache'
    if DIR_INPUT.is_symlink() or p.is_symlink(): raise ValueError('Cache não pode ser link simbólico')
    if p.is_dir() and input('Excluir cache de entrevistas? [s/N] ').lower()=='s': shutil.rmtree(p)
