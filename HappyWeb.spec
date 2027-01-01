# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('web', 'web'), ('LICENCES_TIERCES.md', '.'), ('LICENCE_OpenJarvis_Apache-2.0.txt', '.'), ('modele_entrainement.py', '.'), ('createur.pub', '.')]
binaries = []
hiddenimports = ['happy_systeme', 'pyttsx3.drivers.sapi5', 'happy_serveur', 'happy_direct', 'happy_outils', 'happy_code', 'happy_pc', 'happy_memoire', 'happy_recherche', 'happy_routines', 'happy_diagnostic', 'happy_mobile', 'happy_spotify', 'happy_auto', 'happy_profils', 'happy_selection', 'happy_sauvegarde', 'happy_vision', 'happy_proactif', 'happy_push', 'happy_groupe', 'happy_missions', 'happy_rapports', 'happy_registre', 'happy_confiance', 'happy_demarrage', 'happy_ia', 'happy_voix', 'happy_commandes', 'happy_personnalite', 'happy_surveillance', 'happy_conversation', 'happy_domotique', 'happy_fichiers', 'happy_reveil', 'happy_porcupine', 'happy_local', 'happy_ecoute', 'happy_google', 'happy_telegram', 'happy_mcp', 'happy_semantique', 'happy_evolution', 'happy_modele', 'happy_documents', 'happy_accueil', 'happy_journal', 'happy_retours', 'happy_scene', 'happy_point', 'happy_courrier', 'happy_absence', 'happy_filmer', 'happy_musique', 'happy_film', 'happy_projets', 'happy_dev', 'happy_dev_points', 'happy_dev_temps', 'happy_dev_voir', 'happy_dev_methode', 'happy_dev_ias', 'happy_dev_savoir', 'happy_dev_pieges', 'happy_dev_constat', 'happy_dev_exemple', 'happy_dev_jumeau', 'happy_dev_carnet', 'happy_dev_boucle', 'happy_dev_equipe', 'happy_dev_examen', 'happy_dev_sujets', 'happy_dev_sujets_nova', 'happy_claquements', 'happy_focus', 'happy_whatsapp', 'happy_connaissances', 'happy_hud', 'happy_kokoro', 'happy_pocket', 'happy_timbre', 'happy_images', 'happy_gestes', 'happy_modes', 'happy_langue', 'happy_polyglotte', 'happy_social', 'happy_notes', 'happy_securite', 'happy_veille', 'happy_navigateur', 'happy_cerveau_agent', 'happy_choix', 'happy_outil_recherche', 'happy_hologramme', 'happy_modeles3d', 'happy_forge', 'happy_pieces', 'happy_locuteurs', 'happy_temps_reel', 'happy_montage', 'happy_allumage', 'happy_fournisseurs', 'happy_passerelle', 'happy_equipe', 'happy_ia_decouverte', 'happy_consignes', 'happy_bilan', 'happy_quotidien', 'happy_reseau', 'happy_serveur_mcp', 'happy_visage', 'happy_video', 'happy_partage', 'happy_emploi', 'happy_ecoledirecte', 'happy_devoirs', 'happy_matin', 'happy_mail', 'happy_maison', 'happy_tele', 'happy_appareils', 'happy_poste', 'happy_sante', 'happy_accord', 'happy_disque', 'happy_quand', 'happy_scanner', 'happy_autonomie', 'happy_createur', 'happy_agent', 'happy_taches_fond', 'happy_domaines', 'happy_coffre', 'happy_secrets', 'happy_telecharge', 'happy_github', 'happy_essais', 'happy_docteur', 'happy_competences', 'happy_archives', 'happy_vigie', 'happy_publication', 'happy_revision', 'happy_python_isole', 'happy_conseil', 'happy_applis', 'happy_applis_essai', 'happy_chemins', 'happy_explication', 'happy_studio', 'happy_portfolio', 'pypdf', 'PIL.ImageGrab', 'cv2', 'cv2', 'comtypes.stream']
hiddenimports += collect_submodules('pyttsx3')
tmp_ret = collect_all('webview')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('piper')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('piper_tts')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('onnxruntime')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('speech_recognition')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('groq')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('dxcam')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('comtypes')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('mss')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pystray')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('kokoro_onnx')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('espeakng_loader')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('phonemizer')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('mediapipe')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('youtube_transcript_api')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('cryptography')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('playwright')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('sherpa_onnx')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('imageio_ffmpeg')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pycaw')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('screen_brightness_control')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('pvporcupine')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('onnx_asr')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('huggingface_hub')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('faster_whisper')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('ctranslate2')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('av')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('tokenizers')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['happy_web.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='HappyWeb',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['happy.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='HappyWeb',
)
