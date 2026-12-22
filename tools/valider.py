#!/usr/bin/env python3
"""Contrôle une édition d'Aube avant publication.

Usage : python3 tools/valider.py editions/AAAA-MM-JJ.json [--format-seul] [--interdits "mot1|mot2"]
Code de sortie : 0 = tout va bien, 1 = erreurs de FORMAT (ne pas publier),
2 = format correct mais émission mal équilibrée (à réécrire).
"""
import argparse, collections, json, os, re, sys

CATS = set("une monde france local eco bourse tech ia nothing jeux rh sirh sciences sport culture".split())
IMPORTANCES = {"une", "important", "savoir"}
COURTS = ("ouverture", "en bref", "dates", "clôture", "manqué")
TICS = ["ce qui me frappe", "ce que je retiens", "ce qui m'étonne", "ce qui m'intéresse", "moi je retiens",
        "la vraie question", "ce qui est intéressant"]
A_VARIER = ["vraie avancée ou", "je nuance", "petit retour en arrière", "manette en main", "rien de tout ça n'est"]

def nb(t):
    return len(re.sub(r"<[a-z ]+>", " ", t).split())

def que_question(t):
    """La réplique ne contient que des questions courtes : elle n'apporte rien au fond."""
    phrases = [p for p in re.split(r"(?<=[.!?…])\s+", t.strip()) if p]
    return nb(t) <= 20 and all(p.endswith("?") for p in phrases)

def controle_format(d, chemin, interdits):
    e = []
    jour = os.path.basename(chemin)[:10]
    if d.get("date") != jour:
        e.append(f"date {d.get('date')} différente du nom du fichier")
    index = os.path.join(os.path.dirname(chemin) or ".", "index.json")
    if os.path.exists(index):
        ix = json.load(open(index, encoding="utf-8"))
        ds = ix.get("dates", [])
        if ds != sorted(set(ds)) or len(ds) > 30:
            e.append("index.json : dates non triées, en double ou plus de 30")
        if jour not in ds or ix.get("latest") != max(ds, default=None):
            e.append("index.json : édition absente ou latest incorrect")
    for k in ("headline", "tagline"):
        if not str(d.get(k) or "").strip():
            e.append(f"{k} vide")
    if len(d.get("thirty") or []) != 5:
        e.append("thirty doit contenir 5 phrases")
    arts = d.get("articles") or []
    if not 50 <= len(arts) <= 80:
        e.append(f"{len(arts)} articles (50 à 80 attendus)")
    for k, n in collections.Counter(a.get("id") for a in arts).items():
        if n > 1 or not k:
            e.append(f"identifiant en double ou vide : {k}")
    for a in arts:
        i = a.get("id")
        if a.get("cat") not in CATS or a.get("importance") not in IMPORTANCES:
            e.append(f"{i} : catégorie ou importance inconnue")
        if not str(a.get("url", "")).startswith("https://"):
            e.append(f"{i} : url non https")
        if not all(str(a.get(k) or "").strip() for k in ("title", "summary", "source")):
            e.append(f"{i} : titre, résumé ou source vide")
        if a.get("importance") in ("une", "important") and not a.get("context"):
            e.append(f"{i} : context manquant")
        if a.get("cat") == "une" and a.get("importance") != "une":
            e.append(f"{i} : importance « une » attendue")
        if a.get("cat") == "nothing" and a.get("reliability") not in ("confirmé", "assez fiable", "faible"):
            e.append(f"{i} : reliability manquante")
    if not any(a.get("cat") == "bourse" and all(x in a["title"] + a["summary"] for x in ("CAC 40", "S&P 500", "Nasdaq")) for a in arts):
        e.append("aucun article bourse avec les trois indices")
    if not any(str(a.get("id")).startswith("rattrapage-") for a in arts):
        e.append("aucun article de rattrapage")
    vus = set()
    for x in d.get("alerts") or []:
        t, j = x.get("title"), str(x.get("date"))
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", j) or j < jour:
            e.append(f"alerte passée ou mal datée : {t}")
        if x.get("cat") not in CATS or not str(x.get("url", "")).startswith("https://"):
            e.append(f"alerte : catégorie ou url incorrecte : {t}")
        if (t, j) in vus:
            e.append(f"alerte en double : {t}")
        vus.add((t, j))
    s = d.get("script") or {}
    ch = s.get("chapters") or []
    if s.get("hosts") != {"A": "Léa", "B": "Hugo"}:
        e.append("hosts doit être Léa et Hugo")
    if len(ch) < 3 or ch[1].get("title") != "Si tu as manqué ces derniers jours":
        e.append("le chapitre 2 doit être « Si tu as manqué ces derniers jours »")
    total, avant = 0, None
    for c in ch:
        n = 0
        for l in c.get("lines") or []:
            t = str(l.get("text") or "")
            if l.get("who") not in ("A", "B") or "style" in l or not t.strip():
                e.append(f"réplique incorrecte dans « {c.get('title')} »"); continue
            n += nb(t)
            if nb(t) > 60:
                e.append(f"plus de 60 mots : {t[:50]}")
            m = re.search(r"[\wÀ-ÿ'’-]+", t)
            premier = m.group(0).lower() if m else ""
            if premier and premier == avant:
                e.append(f"même premier mot que la réplique d'avant : {t[:50]}")
            avant = premier
            bas = t.lower().replace("’", "'")
            if re.search(r"\bdans (\d+|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|quelques) jours?\b", bas):
                e.append(f"« dans X jours » : {t[:50]}")
            e += [f"tic interdit « {x} »" for x in TICS if x in bas]
        if not 1 <= n <= 450:
            e.append(f"chapitre « {c.get('title')} » : {n} mots (450 au plus)")
        total += n
    if not 3000 <= total <= 3600:
        e.append(f"émission de {total} mots (3000 à 3600)")
    if interdits and re.search(interdits, json.dumps(d, ensure_ascii=False), re.I):
        e.append("un mot personnel interdit apparaît dans l'édition")
    return e

def controle_emission(d):
    e, info = [], []
    ch = d["script"]["chapters"]
    noms = d["script"]["hosts"]
    lignes = [(l["who"], l["text"]) for c in ch for l in c["lines"]]
    total = sum(nb(t) for _, t in lignes)
    part = {w: sum(nb(t) for v, t in lignes if v == w) / total for w in "AB"}
    info.append("part des mots : " + ", ".join(f"{noms[w]} {part[w]:.0%}" for w in "AB"))
    if min(part.values()) < 0.42:
        e.append(f"temps de parole déséquilibré ({min(part.values()):.0%}, 42 % au moins pour chacun)")
    for w in "AB":
        l = [t for v, t in lignes if v == w]
        q = sum(map(que_question, l)) / len(l)
        longues = sum(nb(t) >= 25 for t in l)
        info.append(f"{noms[w]} : {q:.0%} de simples questions, {longues} explications de 25 mots ou plus")
        if q > 0.30:
            e.append(f"{noms[w]} ne fait que questionner dans {q:.0%} de ses répliques (30 % au plus)")
        if longues < 12:
            e.append(f"{noms[w]} n'a que {longues} explications de 25 mots ou plus (12 au moins)")
    for c in ch:
        if any(x in c["title"].lower() for x in COURTS):
            continue
        n = {w: sum(nb(l["text"]) for l in c["lines"] if l["who"] == w) for w in "AB"}
        if sum(n.values()) >= 150 and min(n.values()) / sum(n.values()) < 0.25:
            w = min(n, key=n.get)
            e.append(f"« {c['title']} » : {noms[w]} n'a que {n[w] / sum(n.values()):.0%} des mots (25 % au moins)")
        for a, b in zip(c["lines"], c["lines"][1:]):
            if a["who"] == b["who"]:
                e.append(f"« {c['title']} » : {noms[a['who']]} parle deux fois de suite")
                break
    texte = " ".join(t for _, t in lignes).lower().replace("’", "'")
    info += [f"formule usée, à varier : « {x} »" for x in A_VARIER if x in texte]
    return e, info

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("edition"); ap.add_argument("--format-seul", action="store_true")
    ap.add_argument("--interdits", default="")
    a = ap.parse_args()
    try:
        d = json.load(open(a.edition, encoding="utf-8"))
        f = controle_format(d, a.edition, a.interdits)
    except Exception as x:
        print(f"FORMAT : lecture impossible ({type(x).__name__} : {x})"); return 1
    for x in f:
        print("FORMAT :", x)
    if f and a.format_seul:
        return 1
    if a.format_seul:
        print("Format correct."); return 0
    try:
        m, info = controle_emission(d)
    except Exception as x:
        print(f"ÉMISSION : contrôle impossible ({x})"); return 1
    for x in info: print("info :", x)
    for x in m: print("ÉMISSION :", x)
    if not f and not m: print("Tout est bon.")
    return 1 if f else 2 if m else 0

if __name__ == "__main__":
    sys.exit(main())
