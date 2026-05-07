# yt-dlp HTTP Service

Mini-Flask-App: nimmt YouTube-URL via POST, gibt MP3-Audio zurück. Wird vom n8n-Workflow als HTTP-Endpoint genutzt — keine Shell-Rechte in n8n nötig.

## Endpoints

```
GET  /health                            -> { "status": "ok" }
POST /audio { "url": "<youtube>" }      -> MP3 binary (audio/mpeg)
```

Optional Auth: `X-API-Key` Header — wird aktiviert wenn Env-Var `YT_DLP_SECRET` gesetzt ist.

## Deploy auf Render.com (empfohlen, free)

1. Account auf [render.com](https://render.com) (GitHub-Login geht).
2. **Neues Repo auf GitHub** anlegen, z.B. `feldstation-ytdlp`. Diese 4 Dateien hochladen:
   - `app.py`
   - `Dockerfile`
   - `requirements.txt`
   - `render.yaml`
3. Render → **New +** → **Blueprint** → das Repo auswählen → Apply.
4. Render baut den Docker-Container und gibt dir eine URL: `https://feldstation-ytdlp.onrender.com`
5. Unter **Environment** den auto-generierten `YT_DLP_SECRET` kopieren — den brauchst du für n8n.

### Alternative: Railway.app

```bash
# In ytdlp_service/ Ordner
railway login
railway init
railway up
railway variables set YT_DLP_SECRET=$(openssl rand -hex 16)
railway domain
```

### Alternative: lokal auf deinem Mac

```bash
cd ytdlp_service
pip install -r requirements.txt
brew install ffmpeg yt-dlp
python app.py
# läuft auf http://localhost:8000
```

Dann in n8n als Service-URL `http://host.docker.internal:8000` (Docker-Mac) oder lokale IP eintragen.

## Test

```bash
# Health
curl https://<deine-url>/health
# → {"status":"ok"}

# Audio (-O speichert die MP3-Antwort in eine Datei)
curl -X POST https://<deine-url>/audio \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <dein-secret>" \
  -d '{"url":"https://www.youtube.com/watch?v=ftR7u2LxpLI"}' \
  -o test.mp3

ls -lh test.mp3   # sollte ~5-15 MB sein
```

Wenn das funktioniert, kannst du die n8n-v8-Workflow-URL eintragen.

## Limits & Hinweise

- **25 MB Whisper-Limit**: der Service lehnt Audios > 24 MB mit HTTP 413 ab.
- **Render Free Tier schläft nach 15 Min ohne Traffic**: der erste Call danach dauert 30-50 Sek (Cold Start). Folge-Calls < 1 Sek Init.
- **YouTube blockiert manchmal yt-dlp**: bei `Sign in to confirm you're not a bot` Fehlern → Cookies hinterlegen über `--cookies-from-browser` oder eine `cookies.txt`.
- **Quota / Rate Limit**: Render Free hat 750 Stunden/Monat — reicht für 24/7-Betrieb eines Services. CPU-Time ist begrenzt; bei sehr vielen parallelen Calls Free-Plan upgraden.

## Sicherheit

- **`YT_DLP_SECRET` IMMER setzen** in Production — sonst kann jeder den Service als kostenlosen YouTube-Downloader missbrauchen.
- URL wird vor `yt-dlp` regex-validiert (nur YouTube-Pattern). Schützt vor Command-Injection.
- Service akzeptiert NUR JSON-Body und nur `url`-Feld. Keine Shell-Args werden direkt durchgereicht.
