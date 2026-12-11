"""게시 보고 1건을 저장소에 추가하고 GitHub에 올린다.

사용법:
  python tools/add_report.py --report 보고.json --images 1.png 2.png ... [--screenshots 캡처.png ...]

보고.json 형식 (images / screenshots 는 적지 않는다. 이 스크립트가 채운다):
  {"brand": "boosting|trip|marketing", "lang": "ko|en|taglish|...", "postedAt": "2026-12-04T11:30:00+09:00",
   "title": "...", "platforms": [{"name": "Instagram", "account": "@...", "url": "https://...", "comment": "..."}],
   "size": "1080×1350", "caption": "...", "tags": "...", "note": "없음"}

같은 id(구분-날짜시각-언어)로 다시 실행하면 그 보고를 덮어쓴다.
"""
import argparse
import datetime as dt
import json
import pathlib
import re
import shutil
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
IMG = REPORTS / "img"


def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 실패:\n{r.stdout}\n{r.stderr}")
    return r


def png_size(p: pathlib.Path):
    with open(p, "rb") as f:
        head = f.read(24)
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", head[16:24])
    return None


def make_id(r: dict) -> str:
    brand = r.get("brand")
    if brand not in ("boosting", "trip", "marketing"):
        raise SystemExit('brand 는 "boosting", "trip", "marketing" 중 하나여야 합니다.')
    lang = str(r.get("lang", "")).strip().lower()
    if not re.fullmatch(r"[a-z]{2,10}", lang):
        raise SystemExit('lang 은 "ko", "en", "taglish" 같은 영문 소문자여야 합니다.')
    try:
        t = dt.datetime.fromisoformat(str(r.get("postedAt")))
    except ValueError:
        raise SystemExit('postedAt 은 "2026-12-04T11:30:00+09:00" 형식이어야 합니다.')
    return f"{brand}-{t:%Y%m%d-%H%M}-{lang}"


def copy_files(files, dest: pathlib.Path, prefix: str, rid: str, warn_size: bool):
    out = []
    for i, src in enumerate(files, 1):
        src = pathlib.Path(src)
        if not src.is_file():
            raise SystemExit(f"파일이 없습니다: {src}")
        ext = src.suffix.lower() if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp") else ".png"
        name = f"{prefix}{i:02d}{ext}"
        shutil.copyfile(src, dest / name)
        if warn_size:
            sz = png_size(src)
            if sz and sz != (1080, 1350):
                print(f"경고: {src.name} 크기가 {sz[0]}×{sz[1]} 입니다 (규격 1080×1350).", file=sys.stderr)
        out.append(f"reports/img/{rid}/{name}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", required=True)
    ap.add_argument("--images", nargs="*", default=[])
    ap.add_argument("--screenshots", nargs="*", default=[])
    ap.add_argument("--no-push", action="store_true", help="커밋만 하고 올리지 않음")
    a = ap.parse_args()

    r = json.loads(pathlib.Path(a.report).read_text(encoding="utf-8"))
    rid = make_id(r)

    git("pull", "--rebase", "--autostash", "-q")

    dest = IMG / rid
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    r["id"] = rid
    r["images"] = copy_files(a.images, dest, "", rid, True)
    r["screenshots"] = copy_files(a.screenshots, dest, "s", rid, False)
    r.setdefault("size", "1080×1350")
    (REPORTS / f"{rid}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")

    def commit() -> bool:
        write_index()
        git("add", f"reports/{rid}.json", f"reports/img/{rid}", "reports/index.json")
        if git("diff", "--cached", "--quiet", check=False).returncode == 0:
            return False
        git("commit", "-q", "-m", f"보고 추가: {rid}")
        return True

    if not commit():
        print(f"바뀐 것이 없습니다: {rid}")
        return
    if a.no_push:
        print(f"커밋함(올리지 않음): {rid}")
        return
    for _ in range(4):
        if git("push", "-q", check=False).returncode == 0:
            print(f"올림: {rid} — 1~2분 뒤 사이트에 보입니다.")
            return
        # 다른 세션이 먼저 올렸으면: 내 커밋을 풀고 최신을 받은 뒤 index.json 을 다시 만들어 커밋
        git("reset", "-q", "--mixed", "HEAD~1")
        git("checkout", "-q", "--", "reports/index.json", check=False)
        git("pull", "--rebase", "--autostash", "-q")
        commit()
    raise SystemExit("push 에 4번 실패했습니다. git 상태를 확인하세요.")


def write_index():
    sys.path.insert(0, str(ROOT / "tools"))
    from build_index import build
    (REPORTS / "index.json").write_text(json.dumps(build(), ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
