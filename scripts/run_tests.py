#!/usr/bin/env python3
"""프로그래머스 샘플 테스트케이스로 로컬 정답을 검사한다.

숨겨진 채점 케이스는 프로그래머스에만 있다. 여기서는 문제 페이지의 입출력 예만 사용한다.

사용법:
  python scripts/run_tests.py              # 풀이한 문제만
  python scripts/run_tests.py --all        # 빈 스텁 포함
  python scripts/run_tests.py 178871       # 특정 문제
  python scripts/run_tests.py --sql        # SQL만 (SQLite 근사)
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pg_common import (  # noqa: E402
    PROGRAMMERS_ROOT,
    is_starter_solution,
    iter_problem_dirs,
    load_module,
    run_sql_case,
    values_equal,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="프로그래머스 로컬 테스트")
    parser.add_argument("ids", nargs="*", help="문제 번호 (없으면 전체)")
    parser.add_argument("--level", type=int, default=1, help="채점할 레벨 (기본 1)")
    parser.add_argument("--all", action="store_true", help="아직 안 푼 스텁도 실행")
    parser.add_argument("--sql", action="store_true", help="SQL 문제만")
    parser.add_argument("--python", action="store_true", help="Python 문제만")
    return parser.parse_args()


def wanted(meta: dict, args: argparse.Namespace) -> bool:
    if args.ids and str(meta["id"]) not in set(args.ids):
        return False
    kinds = []
    if args.python:
        kinds.append("algorithm")
    if args.sql:
        kinds.append("database")
    return meta["category"] in kinds


def run_stdio(folder: Path, meta: dict) -> list[str]:
    errors = []
    for index, case in enumerate(meta.get("cases") or [], start=1):
        try:
            completed = subprocess.run(
                [sys.executable, str(folder / "solution.py")],
                input=case["stdin"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
        except Exception as exc:  # noqa: BLE001
            errors.append(f"#{index} 예외: {exc}")
            continue
        if completed.returncode != 0:
            errors.append(f"#{index} stderr={completed.stderr.strip() or completed.returncode}")
            continue
        if completed.stdout != case["stdout"]:
            errors.append(f"#{index} expected={case['stdout']!r} actual={completed.stdout!r}")
    if not meta.get("cases"):
        errors.append("샘플 테스트케이스가 없습니다")
    return errors


def run_python(folder: Path, meta: dict) -> list[str]:
    if meta.get("interface") == "stdio":
        return run_stdio(folder, meta)
    errors = []
    module = load_module(folder / "solution.py")
    if not hasattr(module, "solution"):
        return ["solution() 함수가 없습니다"]
    for index, case in enumerate(meta.get("cases") or [], start=1):
        try:
            actual = module.solution(*case["args"])
        except Exception as exc:  # noqa: BLE001 - 풀이 예외를 테스트 실패로 보여준다
            errors.append(f"#{index} 예외: {exc}")
            continue
        if not values_equal(actual, case["expected"]):
            errors.append(f"#{index} expected={case['expected']!r} actual={actual!r}")
    if not meta.get("cases"):
        errors.append("샘플 테스트케이스가 없습니다")
    return errors


def run_sql(folder: Path, meta: dict) -> list[str]:
    errors = []
    sql = (folder / "solution.sql").read_text(encoding="utf-8").strip()
    if not sql or sql.startswith("--") and "SELECT" not in sql.upper():
        if is_starter_solution(folder / "solution.sql", meta.get("starter") or ""):
            return ["아직 풀지 않은 스텁입니다"]
    for index, case in enumerate(meta.get("cases") or [], start=1):
        try:
            rows = run_sql_case(sql, meta.get("schemas") or [], case)
        except Exception as exc:  # noqa: BLE001
            errors.append(f"#{index} SQL 실행 오류: {exc}")
            continue
        expected_rows = [tuple(row) for row in case["expected"]["rows"]]
        actual_rows = [tuple(row) for row in rows]
        if len(actual_rows) != len(expected_rows) or any(
            len(left) != len(right) or not all(values_equal(a, e) for a, e in zip(left, right))
            for left, right in zip(actual_rows, expected_rows)
        ):
            errors.append(f"#{index} expected={expected_rows!r} actual={actual_rows!r}")
    if not meta.get("cases"):
        errors.append("샘플 테스트케이스가 없습니다 (SQL 예시 파싱 실패)")
    return errors


def main() -> int:
    args = parse_args()
    if not args.sql and not args.python:
        args.python = True
        args.sql = True

    roots = []
    if args.python:
        roots.append(PROGRAMMERS_ROOT / f"level{args.level}")
    if args.sql:
        roots.append(PROGRAMMERS_ROOT / "sql" / f"level{args.level}")

    passed = failed = skipped = 0
    failures = []
    for root in roots:
        if not root.exists():
            continue
        for folder, meta in iter_problem_dirs(root):
            if not wanted(meta, args):
                continue
            solution_name = "solution.py" if meta["category"] == "algorithm" else "solution.sql"
            if not args.all and not args.ids and is_starter_solution(folder / solution_name, meta.get("starter") or ""):
                skipped += 1
                continue
            try:
                errors = run_python(folder, meta) if meta["category"] == "algorithm" else run_sql(folder, meta)
            except Exception as exc:  # noqa: BLE001
                errors = [str(exc)]
            title = f"{meta['id']} {meta['title']}"
            if errors:
                failed += 1
                failures.append((title, errors))
                print(f"FAIL  {title}")
                for error in errors:
                    print(f"      {error}")
            else:
                passed += 1
                print(f"PASS  {title}")

    print(f"\n결과: {passed} passed, {failed} failed, {skipped} skipped (unsolved)")
    if not args.ids and skipped and not args.all:
        print("푼 문제만 실행했습니다. 스텁까지 보려면 --all 을 쓰세요.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
