# Aube

Brief d'actualité du matin, installable sur Android (PWA).

- `index.html` : l'appli
- `editions/AAAA-MM-JJ.json` : une édition par jour, écrite chaque nuit
- `editions/index.json` : `{ "latest": "...", "dates": [...] }`

## Podcast
`tools/podcast.py` transforme l'édition du jour en brief audio (voix Piper `fr-siwis-medium`, Opus 20 kb/s ; 40 kb/s pour Gemini, chapitres).
```
pip install piper-tts
curl -L -o voix.tar.gz https://github.com/rhasspy/piper/releases/download/v0.0.2/voice-fr-siwis-medium.tar.gz && tar xzf voix.tar.gz
python3 tools/podcast.py editions/AAAA-MM-JJ.json --voice fr-siwis-medium.onnx
```
Les 21 derniers fichiers audio sont gardés dans `podcast/` ; au-delà, l’appli affiche la transcription.

### Voix de l'émission
1. **Gemini TTS** (dialogue natif à deux voix, offre gratuite) — secret GitHub `GEMINI_API_KEY` (clé sur aistudio.google.com). Un épisode = 6 à 8 requêtes, toutes avec le même modèle pour garder des voix stables ; l’audio de Gemini n’est jamais recoupé (les chapitres sont des repères) (quota gratuit : 10 par jour et par modèle, avec bascule automatique flash → flash-lite → 3.1 flash, et au moins 25 s entre deux requêtes pour respecter la limite de 3 par minute).
2. **Piper** (open source, version de secours générée la nuit) si Gemini est indisponible ; nouveaux essais automatiques dans la journée (horaires GitHub approximatifs).
3. Pour réenregistrer une édition corrigée, mettre `podcast.voice` à `"a-refaire"` : le modèle lite est alors utilisé, pour ne pas entamer le quota de la nuit.

`veille.yml` échoue, et peut donc envoyer un e-mail, si l’édition du jour manque.
Réglages facultatifs : `GEMINI_VOICE_A` (Léa, défaut Aoede), `GEMINI_VOICE_B` (Hugo, défaut Puck), `GEMINI_TTS_MODELS`.

## Contrôle d'une édition
`python3 tools/valider.py editions/AAAA-MM-JJ.json` vérifie le format (code 1 : ne pas publier) puis l'équilibre du dialogue entre Léa et Hugo (code 2 : à réécrire).
