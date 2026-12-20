#!/usr/bin/env python3
"""쌀먹 캘린더 — Cloudflare Pages Direct Upload 배포 스크립트.

`work/ssalmeok-web/`의 공개 사이트 파일(HTML·assets·data/events.json·robots·sitemap)만
골라 Cloudflare Pages 프로젝트 `todayssal` (https://todayssal.pages.dev/)에 배포한다.
`wrangler`/Node 없이 Python 표준 라이브러리만으로 동작한다.

환경변수
  CF_PAGES_TOKEN          Cloudflare API Token (권한: Cloudflare Pages:Edit) — 필수
  CLOUDFLARE_ACCOUNT_ID   계정 ID (기본값: bdb030994a0ce1994ccaa707a9fa9ce9)
  CF_PAGES_PROJECT        프로젝트 이름 (기본값: todayssal)

사용법
  python3 scripts/deploy_pages.py
  python3 scripts/deploy_pages.py --message "chore: 이벤트 데이터 자동 갱신"
  python3 scripts/deploy_pages.py --dry-run        # 업로드 없이 파일 목록만 확인
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

API = "https://api.cloudflare.com/client/v4"
DEFAULT_ACCOUNT = "bdb030994a0ce1994ccaa707a9fa9ce9"
DEFAULT_PROJECT = "todayssal"
ROOT = Path(__file__).resolve().parent.parent

# 사이트로 공개할 파일만 배포한다(README·scripts·요구사항 등 저장소 파일은 제외).
PUBLIC_FILES = ("index.html", "guide.html", "privacy.html", "manifest.json", "robots.txt", "sitemap.xml",
                "data/events.json", "data/hotdeals.json")
# 있으면 함께 배포하고 없어도 괜찮은 파일/폴더
OPTIONAL_FILES = ("data/affiliate_links.json",)
PUBLIC_DIRS = ("assets",)
OPTIONAL_DIRS = ("data/img",)

CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript",
    ".json": "application/json",
    ".svg": "image/svg+xml",
    ".xml": "application/xml",
    ".txt": "text/plain; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
}


def content_type(name: str) -> str:
    ext = Path(name).suffix.lower()
    if ext in CONTENT_TYPES:
        return CONTENT_TYPES[ext]
    return mimetypes.guess_type(name)[0] or "application/octet-stream"


def collect_files(root: Path) -> dict[str, tuple[bytes, str, str]]:
    """상대경로 -> (bytes, md5 hex, contentType) — Pages 자산 해시는 32자 MD5"""
    files: dict[str, tuple[bytes, str, str]] = {}
    for rel in PUBLIC_FILES:
        p = root / rel
        if not p.is_file():
            raise SystemExit(f"필수 파일이 없습니다: {p}")
        data = p.read_bytes()
        files[rel] = (data, hashlib.md5(data).hexdigest(), content_type(rel))
    for rel in OPTIONAL_FILES:
        p = root / rel
        if not p.is_file():
            continue
        data = p.read_bytes()
        files[rel] = (data, hashlib.md5(data).hexdigest(), content_type(rel))
    for d in PUBLIC_DIRS + OPTIONAL_DIRS:
        base = root / d
        if not base.is_dir():
            if d in OPTIONAL_DIRS:
                continue
            raise SystemExit(f"필수 폴더가 없습니다: {base}")
        for p in sorted(base.rglob("*")):
            if not p.is_file():
                continue
            if p.name == ".DS_Store" or p.name.startswith(".") or p.name.endswith(".tmp"):
                continue
            rel = p.relative_to(root).as_posix()
            data = p.read_bytes()
            files[rel] = (data, hashlib.md5(data).hexdigest(), content_type(rel))
    return files


def cf_request(url: str, method: str, token: str, body: bytes | None = None,
               content_type_header: str | None = None) -> dict:
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "ssalcal-deploy/1.0"}
    if content_type_header:
        headers["Content-Type"] = content_type_header
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:800]
        raise SystemExit(f"Cloudflare API 오류 {e.code} ({method} {url}): {detail}")
    if not payload.get("success", False):
        raise SystemExit(f"Cloudflare API 실패 ({method} {url}): {json.dumps(payload.get('errors'), ensure_ascii=False)[:800]}")
    return payload.get("result")


def multipart(fields: dict[str, str], boundary: str) -> bytes:
    parts: list[bytes] = []
    for name, value in fields.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8")
        )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser(description="Cloudflare Pages Direct Upload 배포 (todayssal)")
    ap.add_argument("--project", default=os.environ.get("CF_PAGES_PROJECT", DEFAULT_PROJECT))
    ap.add_argument("--account", default=os.environ.get("CLOUDFLARE_ACCOUNT_ID", DEFAULT_ACCOUNT))
    ap.add_argument("--directory", default=str(ROOT))
    ap.add_argument("--branch", default=None, help="기본값: 프로젝트의 production_branch")
    ap.add_argument("--message", default="", help="배포 커밋 메시지")
    ap.add_argument("--commit-hash", default="")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    token = os.environ.get("CF_PAGES_TOKEN", "").strip()
    if not token:
        raise SystemExit("CF_PAGES_TOKEN 환경변수가 없습니다.")

    root = Path(args.directory).resolve()
    files = collect_files(root)
    total = sum(len(v[0]) for v in files.values())
    print(f"공개 파일 {len(files)}개 · {total / 1024:.1f} KB")
    for rel in sorted(files):
        print(f"  - {rel}")
    if args.dry_run:
        return 0

    acct, project = args.account, args.project
    base = f"{API}/accounts/{acct}/pages/projects/{project}"

    proj = cf_request(base, "GET", token)
    production_branch = proj.get("production_branch") or "main"
    branch = args.branch or production_branch
    print(f"프로젝트 {project} · production_branch={production_branch} · 배포 branch={branch}")

    upload_token = cf_request(f"{base}/upload-token", "GET", token)["jwt"]
    hashes = sorted({v[1] for v in files.values()})

    body = json.dumps({"hashes": hashes}).encode("utf-8")
    missing = cf_request(f"{API}/pages/assets/check-missing", "POST", upload_token, body, "application/json") or []
    missing_set = set(missing)
    to_upload = [(rel, v) for rel, v in files.items() if v[1] in missing_set]
    print(f"해시 {len(hashes)}개 · 이미 업로드됨 {len(hashes) - len(missing_set)}개 · 새 업로드 {len(to_upload)}개")

    # 같은 해시는 한 번만 보낸다.
    payload = []
    seen: set[str] = set()
    for _rel, (data, h, ct) in to_upload:
        if h in seen:
            continue
        seen.add(h)
        payload.append({
            "key": h,
            "value": base64.b64encode(data).decode("ascii"),
            "metadata": {"contentType": ct},
            "base64": True,
        })
    if payload:
        cf_request(f"{API}/pages/assets/upload", "POST", upload_token,
                   json.dumps(payload).encode("utf-8"), "application/json")
        print(f"자산 업로드 완료 {len(payload)}개")

    cf_request(f"{API}/pages/assets/upsert-hashes", "POST", upload_token,
               json.dumps({"hashes": hashes}).encode("utf-8"), "application/json")

    manifest = {"/" + rel: v[1] for rel, v in files.items()}
    fields = {
        "manifest": json.dumps(manifest, ensure_ascii=False),
        "branch": branch,
        "commit_dirty": "true",
    }
    if args.message:
        fields["commit_message"] = args.message
    if args.commit_hash:
        fields["commit_hash"] = args.commit_hash

    boundary = "----ssalcal" + uuid.uuid4().hex
    data = multipart(fields, boundary)
    deployment = cf_request(f"{base}/deployments", "POST", token, data,
                            f"multipart/form-data; boundary={boundary}")
    dep_id = deployment.get("id", "")
    url = deployment.get("url") or f"https://{project}.pages.dev/"
    print(f"배포 완료: id={dep_id} url={url} stage={deployment.get('latest_stage', {}).get('name')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
