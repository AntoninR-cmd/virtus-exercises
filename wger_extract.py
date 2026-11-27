#!/usr/bin/env python3
"""Extraction de la bibliothèque d'exercices Virtus depuis l'API publique wger.

Usage :  python3 tool/wger_extract.py            (réseau requis, ~10 requêtes)
         python3 tool/wger_extract.py --cache F  (relit une réponse brute déjà téléchargée)

Produit assets/exercises/exercises_v1.json (jeu dérivé publié sous CC-BY-SA 4.0,
décision D5). Règles (FAISABILITE P0-2, DECISIONS lot 3) :
- seuls les exercices et traductions sous CC0, CC-BY ou CC-BY-SA sont gardés ;
- aucune image ni vidéo n'est embarquée (seulement des liens) ;
- chaque entrée garde sa licence, ses auteurs et l'URL source (attribution) ;
- tool/exercises_overrides.json (traductions maison, legacyKey, videoUrl) est
  appliqué par-dessus : ces ajouts sont eux aussi sous CC-BY-SA.
Bibliothèque standard uniquement.
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "exercises" / "exercises_v1.json"
OVERRIDES = ROOT / "tool" / "exercises_overrides.json"
API = "https://wger.de/api/v2/exerciseinfo/?limit=100&offset={offset}"
UA = "virtus-exercise-extractor/1.0"

# Licences wger acceptées (id -> code court). ODbL (5) et toute licence
# inconnue sont exclues.
LICENSES = {
    1: ("CC-BY-SA-3.0", "https://creativecommons.org/licenses/by-sa/3.0/"),
    2: ("CC-BY-SA-4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
    3: ("CC0-1.0", "https://creativecommons.org/publicdomain/zero/1.0/"),
    4: ("CC-BY-4.0", "https://creativecommons.org/licenses/by/4.0/"),
}
LANGS = {2: "en", 12: "fr", 4: "es"}

# Taxonomies fermées de Virtus (FAISABILITE section 3).
MUSCLES = {
    1: "biceps", 2: "shoulders", 3: "serratus", 4: "chest", 5: "triceps",
    6: "abs", 7: "calves", 8: "glutes", 9: "traps", 10: "quads",
    11: "hamstrings", 12: "lats", 13: "brachialis", 14: "obliques", 15: "calves",
}
EQUIPMENT = {
    1: "barbell", 2: "ez_bar", 3: "dumbbell", 4: "mat", 5: "swiss_ball",
    6: "pullup_bar", 7: "bodyweight", 8: "bench", 9: "incline_bench",
    10: "kettlebell", 11: "band", 12: "cable",
}
BODY_PART = {
    10: "abs", 8: "arms", 12: "back", 14: "calves", 15: "cardio",
    11: "chest", 9: "legs", 13: "shoulders",
}

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"[ \t\r\f\v]+")
MAX_DESC = 1500


def fetch_all() -> list[dict]:
    out: list[dict] = []
    offset = 0
    while True:
        req = urllib.request.Request(API.format(offset=offset), headers={"User-Agent": UA, "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = json.load(r)
        out.extend(page["results"])
        if not page.get("next"):
            return out
        offset += 100


def clean_text(raw: str | None) -> str:
    if not raw:
        return ""
    t = raw.replace("</p>", "\n").replace("<br>", "\n").replace("<br/>", "\n").replace("<li>", "\n- ")
    t = html.unescape(TAG_RE.sub("", t))
    lines = [SPACE_RE.sub(" ", l).strip() for l in t.split("\n")]
    t = "\n".join(l for l in lines if l)
    if len(t) > MAX_DESC:
        t = t[:MAX_DESC].rsplit(" ", 1)[0] + "…"
    return t


def clean_name(raw: str | None) -> str:
    return SPACE_RE.sub(" ", html.unescape(raw or "")).strip()


def convert(ex: dict) -> dict | None:
    lic = (ex.get("license") or {}).get("id")
    if lic not in LICENSES:
        return None
    names: dict[str, str] = {}
    aliases: dict[str, list[str]] = {}
    descriptions: dict[str, str] = {}
    authors: list[str] = []

    def add_author(a: str | None) -> None:
        a = (a or "").strip()
        if a and a not in authors:
            authors.append(a)

    add_author(ex.get("license_author"))
    for a in ex.get("author_history") or []:
        add_author(a)
    for tr in ex.get("translations") or []:
        lang = LANGS.get(tr.get("language"))
        if not lang or tr.get("license") not in LICENSES:
            continue
        name = clean_name(tr.get("name"))
        if not name or lang in names:
            continue
        names[lang] = name
        al = [clean_name(a.get("alias") if isinstance(a, dict) else a) for a in tr.get("aliases") or []]
        al = [a for a in al if a and a != name]
        if al:
            aliases[lang] = al
        desc = clean_text(tr.get("description"))
        if desc:
            descriptions[lang] = desc
        add_author(tr.get("license_author"))
        for a in tr.get("author_history") or []:
            add_author(a)
    if not names:
        return None

    cat_id = (ex.get("category") or {}).get("id")
    body = BODY_PART.get(cat_id, "other")
    equipment = sorted({EQUIPMENT[e["id"]] for e in ex.get("equipment") or [] if e.get("id") in EQUIPMENT})
    primary = sorted({MUSCLES[m["id"]] for m in ex.get("muscles") or [] if m.get("id") in MUSCLES})
    secondary = sorted({MUSCLES[m["id"]] for m in ex.get("muscles_secondary") or [] if m.get("id") in MUSCLES} - set(primary))
    category = "cardio" if body == "cardio" else "core" if body == "abs" else "strength"
    if category == "cardio":
        tracking = "time"
    elif equipment and set(equipment) <= {"bodyweight", "mat", "pullup_bar"}:
        tracking = "reps"
    else:
        tracking = "weightReps"

    code, url = LICENSES[lic]
    entry = {
        "id": f"wger:{ex['id']}",
        "names": names,
        "category": category,
        "bodyPart": body,
        "primaryMuscles": primary,
        "secondaryMuscles": secondary,
        "equipment": equipment,
        "tracking": tracking,
        "source": {
            "provider": "wger",
            "license": code,
            "licenseUrl": url,
            "authors": authors,
            "url": f"https://wger.de/exercise/{ex['id']}/view-base",
        },
    }
    if aliases:
        entry["aliases"] = aliases
    if descriptions:
        entry["descriptions"] = descriptions
    if ex.get("variation_group"):
        entry["variationGroup"] = ex["variation_group"]
    return entry


def apply_overrides(entries: list[dict]) -> int:
    if not OVERRIDES.exists():
        return 0
    data = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in entries}
    n = 0
    for ex_id, ov in (data.get("exercises") or {}).items():
        e = by_id.get(ex_id)
        if e is None:
            print(f"  ! override ignoré, exercice absent : {ex_id}", file=sys.stderr)
            continue
        for lang, name in (ov.get("names") or {}).items():
            # Une traduction wger existante est gardée, sauf « force: true ».
            if lang not in e["names"] or ov.get("force"):
                e["names"][lang] = name
        for key in ("legacyKey", "videoUrl", "popular"):
            if key in ov:
                e[key] = ov[key]
        n += 1
    return n


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache", help="fichier JSON brut (liste exerciseinfo) à relire au lieu du réseau")
    ap.add_argument("--save-raw", help="enregistre la réponse brute dans ce fichier")
    args = ap.parse_args()

    raw = json.loads(Path(args.cache).read_text(encoding="utf-8")) if args.cache else fetch_all()
    if args.save_raw:
        Path(args.save_raw).write_text(json.dumps(raw, ensure_ascii=False), encoding="utf-8")

    entries = [e for e in (convert(x) for x in raw) if e]
    entries.sort(key=lambda e: int(e["id"].split(":")[1]))
    n_ov = apply_overrides(entries)
    doc = {
        "schema": "virtus.exercises",
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "license": "CC-BY-SA-4.0",
        "attribution": "Exercise data from wger (https://wger.de), by the wger community; "
                       "adapted by Virtus (translations, taxonomy). Each entry lists its license and authors.",
        "exercises": entries,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    langs = {l: sum(1 for e in entries if l in e["names"]) for l in ("en", "fr", "es")}
    print(f"{len(raw)} exercices wger, {len(entries)} retenus, {n_ov} overrides ; noms {langs} ; "
          f"{OUT.stat().st_size // 1024} Ko -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
