"""reports/*.json 을 모아 reports/index.json 을 만든다. (GitHub Actions 배포 때 실행)"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"


def build() -> list:
    items = []
    for f in sorted(REPORTS.glob("*.json")):
        if f.name == "index.json":
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # 깨진 파일 하나 때문에 전체가 멈추지 않게
            print(f"건너뜀 {f.name}: {e}", file=sys.stderr)
            continue
        if isinstance(data, dict):
            data.setdefault("id", f.stem)
            items.append(data)
    items.sort(key=lambda r: str(r.get("postedAt", "")), reverse=True)
    return items


if __name__ == "__main__":
    items = build()
    (REPORTS / "index.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"index.json: {len(items)}건")
