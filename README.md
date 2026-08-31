# algorithm

[프로그래머스](https://school.programmers.co.kr/) 위주로 알고리즘·코딩테스트 문제를 푸는 저장소입니다.

Level 1 Python3 + MySQL 문제와 **입출력 예 테스트케이스**를 받아 두었습니다. 숨겨진 채점 케이스는 프로그래머스에만 있습니다.

## 로컬 테스트

```bash
python scripts/run_tests.py              # 이미 푼 문제만 (Level 1)
python scripts/run_tests.py 42576        # 특정 문제
python scripts/run_tests.py --level 2    # Level 2 채점
python scripts/run_tests.py --level 2 12909  # Level 2 특정 문제
python scripts/run_tests.py --python     # Python만
python scripts/run_tests.py --sql        # SQL만 (SQLite로 예시 데이터 실행)
python scripts/run_tests.py --all        # 빈 스텁 포함
```

풀이는 각 문제 폴더의 `solution.py` 또는 `solution.sql`만 수정하면 됩니다.

## 디렉터리 구조

```text
.
├── programmers/
│   ├── catalog.json      # Level 1 목록
│   ├── level1/           # Python 문제
│   │   └── {번호}_{이름}/
│   │       ├── solution.py
│   │       └── tests.json   # 입출력 예
│   ├── level2/ ~ level5/
│   └── sql/level1/       # MySQL 문제
│       └── {번호}_{이름}/
│           ├── solution.sql
│           └── tests.json
├── scripts/
│   ├── fetch_problems.py # 레벨별 목록·샘플 테스트 받기
│   └── run_tests.py      # 로컬 채점
└── templates/
```

문제 본문은 저장하지 않습니다. 링크는 `tests.json`의 `url`을 보면 됩니다.

## 문제 다시 받기

```bash
python scripts/fetch_problems.py             # Level 1 (캐시 사용)
python scripts/fetch_problems.py --level 2   # Level 2
python scripts/fetch_problems.py --level 1 2 # 여러 레벨
python scripts/fetch_problems.py --level 2 --refresh # 다시 받기
```

이미 수정한 `solution.py` / `solution.sql`은 덮어쓰지 않습니다.

## 진행 현황

| 구분 | 문제 수 |
|------|---------|
| Level 1 Python | 88 |
| Level 1 SQL | 31 |
| Level 2+ | 아직 없음 |
