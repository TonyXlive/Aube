import base64, json, os, subprocess, sys, tempfile, time, urllib.error, urllib.request
API = "https://api.mistral.ai/v1"
CLE = os.environ.get("MISTRAL_API_KEY", "").strip()
R = {"cle_presente": bool(CLE), "essais": []}

def appel(chemin, corps=None):
    q = urllib.request.Request(API + chemin, data=json.dumps(corps).encode() if corps else None,
                               headers={"Authorization": "Bearer " + CLE, "Content-Type": "application/json"})
    with urllib.request.urlopen(q, timeout=180) as r:
        return json.loads(r.read()), {k.lower(): v for k, v in r.headers.items() if "limit" in k.lower()}

def fini(code):
    json.dump(R, open("essai/rapport.json", "w"), ensure_ascii=False, indent=1); sys.exit(code)

if not CLE: fini(1)
try:
    R["modeles"] = sorted({m["id"] for m in appel("/models")[0]["data"] if "tts" in m["id"]})
except urllib.error.HTTPError as e:
    R["modeles"] = f"HTTP {e.code} {e.read()[:200].decode('utf8', 'ignore')}"
    if e.code == 401: fini(1)

def dire(modele, voix, texte, dst):
    for n in range(4):
        try:
            d, h = appel("/audio/speech", {"model": modele, "input": texte, "voice_id": voix, "language": "fr", "response_format": "wav"})
            open(dst, "wb").write(base64.b64decode(d["audio_data"])); R["limites"] = h
            return
        except urllib.error.HTTPError as e:
            m = e.read()[:300].decode("utf8", "ignore")
            R["essais"].append(f"{modele} {voix} HTTP {e.code} {m}")
            if e.code in (429, 500, 502, 503) and n < 3: time.sleep(20); continue
            raise RuntimeError(m)

lignes = json.load(open("essai/lignes.json"))
R["caracteres"] = sum(len(t) for _, t in lignes)
tmp = tempfile.mkdtemp(); ok = False
candidats = ["voxtral-mini-tts-3-0"] + ([m for m in R["modeles"] if m != "voxtral-mini-tts-3-0"][::-1] if isinstance(R["modeles"], list) else [])
modele = None
for m in candidats:
    try: dire(m, "voice_589", "Bonjour, ici Léa.", tmp + "/t.wav"); modele = m; break
    except Exception as x: R["essais"].append(f"{m} : {x}"[:300])
R["modele"] = modele
if not modele: fini(1)
for nom, a, b in (("lea-julien", "voice_589", "voice_3159"), ("lea-baptiste", "voice_589", "voice_3161"), ("camille-julien", "voice_3141", "voice_3159")):
    try:
        t0 = time.time(); parts = []
        for i, (w, t) in enumerate(lignes):
            f = f"{tmp}/{nom}{i}.wav"; dire(modele, a if w == "A" else b, t, f)
            g = f[:-4] + "n.wav"
            # même volume pour chaque réplique, silences des bords retirés, courte respiration entre deux
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f, "-af",
                "silenceremove=start_periods=1:start_threshold=-50dB,areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                "loudnorm=I=-16:TP=-1.5,apad=pad_dur=0.28", "-ac", "1", "-ar", "24000", g], check=True)
            parts.append(g)
        open(tmp + "/l.txt", "w").writelines(f"file '{p}'\n" for p in parts)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", tmp + "/l.txt",
                        "-c:a", "libmp3lame", "-b:a", "128k", f"essai/{nom}.mp3"], check=True)
        R["essais"].append(f"{nom} : ok en {time.time() - t0:.0f} s"); ok = True
    except Exception as x:
        R["essais"].append(f"{nom} : {x}"[:300])
fini(0 if ok else 1)
