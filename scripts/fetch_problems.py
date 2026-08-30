#!/usr/bin/env python3
"""프로그래머스 문제(Python3 + MySQL)와 입출력 예 테스트케이스를 레벨별로 가져온다.

사용법:
  python scripts/fetch_problems.py                 # Level 1 (캐시 사용)
  python scripts/fetch_problems.py --level 2       # Level 2
  python scripts/fetch_problems.py --level 1 2     # 여러 레벨
  python scripts/fetch_problems.py --level 2 --refresh  # 프로그래머스에서 다시 받기
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pg_common import (  # noqa: E402
    PROGRAMMERS_ROOT,
    algorithm_cases,
    database_payload,
    dump_json,
    extract_attr,
    extract_starter,
    parse_signature,
    problem_dirname,
)

LIST_URL = "https://school.programmers.co.kr/api/v2/school/challenges"
LESSON_URL = "https://school.programmers.co.kr/learn/courses/30/lessons/{id}"
USER_AGENT = "Mozilla/5.0 (compatible; algorithm-practice; +https://github.com/KeunwooKim/algorithm)"
CACHE_DIR = PROGRAMMERS_ROOT / ".cache" / "lessons"


def catalog_path(level: int) -> Path:
    if level == 1:
        return PROGRAMMERS_ROOT / "catalog.json"
    return PROGRAMMERS_ROOT / f"catalog-level{level}.json"


def http_get(url: str, params: dict | None = None) -> bytes:
    if params:
        url = url + "?" + urllib.parse.urlencode(params, doseq=True)
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "*/*"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read()


def fetch_level_list(level: int) -> list[dict]:
    items: list[dict] = []
    page = 1
    while True:
        payload = json.loads(
            http_get(
                LIST_URL,
                {
                    "page": page,
                    "perPage": 20,
                    "order": "recent",
                    "levels[]": level,
                    "languages[]": ["mysql", "python3"],
                },
            )
        )
        batch = payload.get("result") or []
        items.extend(batch)
        total_pages = int(payload.get("totalPages") or page)
        if page >= total_pages or not batch:
            break
        page += 1
        time.sleep(0.15)
    return items


def lesson_html(problem_id: int, language: str, refresh: bool) -> str:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = CACHE_DIR / f"{problem_id}_{language}.html"
    if cache_path.exists() and not refresh:
        return cache_path.read_text(encoding="utf-8")
    html_text = http_get(LESSON_URL.format(id=problem_id), {"language": language}).decode("utf-8", "replace")
    cache_path.write_text(html_text, encoding="utf-8")
    time.sleep(0.15)
    return html_text


def write_algorithm(item: dict, html_text: str, level: int, overwrite_stub: bool) -> dict:
    problem_id = item["id"]
    title = item["title"]
    starter = extract_starter(html_text) or "def solution(*args):\n    return None\n"
    params = parse_signature(starter)
    interface = extract_attr(html_text, "data-interface-type") or "function"
    cases = algorithm_cases(html_text, params, interface)
    folder = PROGRAMMERS_ROOT / f"level{level}" / problem_dirname(problem_id, title)
    folder.mkdir(parents=True, exist_ok=True)
    solution_path = folder / "solution.py"
    if overwrite_stub or not solution_path.exists():
        solution_path.write_text(starter.rstrip() + "\n", encoding="utf-8")
    meta = {
        "id": problem_id,
        "title": title,
        "url": f"https://school.programmers.co.kr/learn/courses/30/lessons/{problem_id}?language=python3",
        "level": item.get("level", level),
        "part": item.get("partTitle"),
        "category": "algorithm",
        "language": "python3",
        "interface": interface,
        "params": params,
        "starter": starter,
        "cases": cases,
    }
    dump_json(folder / "tests.json", meta)
    return {"id": problem_id, "title": title, "kind": "algorithm", "cases": len(cases), "dir": str(folder.relative_to(PROGRAMMERS_ROOT))}


def write_database(item: dict, html_text: str, level: int, overwrite_stub: bool) -> dict:
    problem_id = item["id"]
    title = item["title"]
    starter = extract_starter(html_text) or "-- 코드를 작성해주세요\n"
    payload = database_payload(html_text)
    folder = PROGRAMMERS_ROOT / "sql" / f"level{level}" / problem_dirname(problem_id, title)
    folder.mkdir(parents=True, exist_ok=True)
    solution_path = folder / "solution.sql"
    if overwrite_stub or not solution_path.exists():
        solution_path.write_text(starter.rstrip() + "\n", encoding="utf-8")
    meta = {
        "id": problem_id,
        "title": title,
        "url": f"https://school.programmers.co.kr/learn/courses/30/lessons/{problem_id}?language=mysql",
        "level": item.get("level", level),
        "part": item.get("partTitle"),
        "category": "database",
        "language": "mysql",
        "starter": starter,
        "schemas": payload["schemas"],
        "cases": payload["cases"],
    }
    dump_json(folder / "tests.json", meta)
    return {
        "id": problem_id,
        "title": title,
        "kind": "database",
        "cases": len(payload["cases"]),
        "dir": str(folder.relative_to(PROGRAMMERS_ROOT)),
    }


def fetch_level(level: int, refresh: bool) -> None:
    print(f"Level {level} 목록을 가져오는 중...")
    items = fetch_level_list(level)
    print(f"총 {len(items)}문제")

    catalog = []
    missing_cases = []
    for index, item in enumerate(items, start=1):
        problem_id = item["id"]
        print(f"[{index}/{len(items)}] {problem_id} {item['title']}")
        html_py = lesson_html(problem_id, "python3", refresh)
        category = extract_attr(html_py, "data-challenge-category") or "algorithm"
        if category == "database":
            html_sql = lesson_html(problem_id, "mysql", refresh)
            info = write_database(item, html_sql, level, overwrite_stub=False)
        else:
            info = write_algorithm(item, html_py, level, overwrite_stub=False)
        catalog.append({**item, **info})
        if info["cases"] == 0:
            missing_cases.append(info)

    dump_json(
        catalog_path(level),
        {
            "source": f"https://school.programmers.co.kr/learn/challenges?order=recent&levels={level}&languages=mysql,python3",
            "level": level,
            "count": len(catalog),
            "problems": catalog,
        },
    )
    print(f"완료: Level {level} {len(catalog)}문제, 샘플 케이스 없음: {len(missing_cases)}")
    for info in missing_cases:
        print(f"  - {info['id']} {info['title']} ({info['kind']})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="프로그래머스 문제·입출력 예 수집")
    parser.add_argument("--level", nargs="+", type=int, default=[1], help="수집할 레벨 (기본 1)")
    parser.add_argument("--refresh", action="store_true", help="프로그래머스에서 HTML을 다시 받는다")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    for level in args.level:
        fetch_level(level, args.refresh)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
