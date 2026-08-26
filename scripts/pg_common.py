"""프로그래머스 문제 HTML에서 샘플 테스트만 뽑고, 로컬에서 실행한다."""

from __future__ import annotations

import ast
import html
import importlib.util
import json
import re
import sqlite3
import traceback
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
PROGRAMMERS_ROOT = REPO_ROOT / "programmers"
RESULT_HEADERS = {"result", "return", "결과", "출력", "answer", "출력값"}
SKIP_HEADERS = {"설명", "비고", "example", "예"}


def slug_title(title: str) -> str:
    cleaned = re.sub(r"[^\w가-힣]+", "_", title, flags=re.UNICODE)
    return cleaned.strip("_")


def problem_dirname(problem_id: int, title: str) -> str:
    return f"{problem_id}_{slug_title(title)}"


def strip_tags(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text).strip()


def parse_cell(text: str) -> Any:
    text = strip_tags(text)
    if text == "":
        return ""
    upper = text.upper()
    if upper == "NULL":
        return None
    lower = text.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        return ast.literal_eval(text)
    except (SyntaxError, ValueError):
        pass
    try:
        return ast.literal_eval(text.replace("true", "True").replace("false", "False").replace("null", "None"))
    except (SyntaxError, ValueError):
        return text


def extract_attr(html_text: str, name: str) -> str | None:
    match = re.search(rf'{re.escape(name)}="([^"]*)"', html_text)
    return html.unescape(match.group(1)) if match else None


def extract_starter(html_text: str) -> str:
    match = re.search(
        r'<textarea hidden id="code" name="code">(.*?)</textarea>',
        html_text,
        flags=re.S,
    )
    if match:
        return html.unescape(match.group(1)).replace("\r\n", "\n").strip("\n")
    match = re.search(
        r'name="initial_code_[^"]+"[^>]*value="([^"]*)"',
        html_text,
        flags=re.S,
    )
    if match:
        return html.unescape(match.group(1)).replace("\r\n", "\n").strip("\n")
    return ""


def parse_tables(html_text: str) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    for table_html in re.findall(r"<table class=\"table\">(.*?)</table>", html_text, flags=re.S):
        headers = [strip_tags(cell) for cell in re.findall(r"<th[^>]*>(.*?)</th>", table_html, flags=re.S)]
        rows: list[list[str]] = []
        for tr in re.findall(r"<tr>(.*?)</tr>", table_html, flags=re.S):
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, flags=re.S)
            if cells:
                rows.append([strip_tags(cell) for cell in cells])
        if headers:
            tables.append({"headers": headers, "rows": rows})
    return tables


def parse_signature(starter: str) -> list[str]:
    match = re.search(r"def\s+solution\s*\((.*?)\)\s*:", starter, flags=re.S)
    if not match:
        return []
    raw = match.group(1).strip()
    if not raw or raw == "*args":
        return []
    params = []
    for part in raw.split(","):
        name = part.strip()
        if not name or name in {"self", "/"}:
            continue
        name = name.split(":")[0].strip()
        name = name.split("=")[0].strip()
        if name:
            params.append(name)
    return params


def _is_schema_table(headers: list[str]) -> bool:
    normalized = [re.sub(r"\s+", "", h).lower() for h in headers]
    if not normalized:
        return False
    if tuple(normalized[:3]) in {
        ("columnname", "type", "nullable"),
        ("name", "type", "nullable"),
        ("컬럼명", "타입", "nullable"),
    }:
        return True
    return normalized[0] in {"name", "columnname", "컬럼명"} and "type" in normalized and "nullable" in normalized


def io_section(html_text: str) -> str | None:
    match = re.search(
        r"<h[3-6][^>]*>\s*(?:<strong>)?\s*\[?입출력 예(?:제)?\]?\s*(?:</strong>)?\s*</h[3-6]>(.*?)(?=<h[3-6]|$)",
        html_text,
        flags=re.S | re.I,
    )
    return match.group(1) if match else None


def _row_cases(table: dict[str, Any], params: list[str]) -> list[dict[str, Any]]:
    headers = table["headers"]
    skip_idx = {i for i, header in enumerate(headers) if header.strip().lower() in SKIP_HEADERS}
    result_idx = next((i for i, header in enumerate(headers) if header.strip().lower() in RESULT_HEADERS), None)
    if result_idx is None:
        result_idx = len(headers) - 1
        while result_idx in skip_idx and result_idx > 0:
            result_idx -= 1

    named = {header: i for i, header in enumerate(headers)}
    if params and all(name in named for name in params):
        arg_indices = [named[name] for name in params]
    else:
        arg_indices = [i for i in range(len(headers)) if i != result_idx and i not in skip_idx]

    cases = []
    for row in table["rows"]:
        if len(row) < len(headers):
            continue
        args = [parse_cell(row[i]) for i in arg_indices]
        expected = parse_cell(row[result_idx])
        cases.append({"args": args, "expected": expected})
    return cases


def _transposed_case(table: dict[str, Any], params: list[str]) -> dict[str, Any] | None:
    mapping: dict[str, Any] = {}
    for row in table["rows"]:
        if len(row) < 2:
            continue
        mapping[row[0].strip()] = parse_cell(row[1])
    expected_key = next((key for key in mapping if key.strip().lower() in RESULT_HEADERS or key.strip() == "출력"), None)
    if expected_key is None:
        return None
    expected = mapping[expected_key]
    if params and all(name in mapping for name in params):
        args = [mapping[name] for name in params]
    else:
        args = [value for key, value in mapping.items() if key != expected_key]
    return {"args": args, "expected": expected}


def _prose_cases(section: str, params: list[str]) -> list[dict[str, Any]]:
    if len(params) != 1:
        return []
    cases = []
    for match in re.finditer(r'"([^"]+)"이면\s+(-?\d+)', section):
        cases.append({"args": [match.group(1)], "expected": int(match.group(2))})
    return cases


def stdio_cases(html_text: str) -> list[dict[str, Any]]:
    blocks = re.findall(
        r"<p>\s*(입력|출력)\s*</p>\s*<div class=\"highlight\"><pre class=\"codehilite\"><code>(.*?)</code></pre></div>",
        html_text,
        flags=re.S,
    )
    cases: list[dict[str, Any]] = []
    pending_input: str | None = None
    for kind, body in blocks:
        text = html.unescape(body).replace("\r\n", "\n")
        if not text.endswith("\n"):
            text += "\n"
        if kind == "입력":
            pending_input = text
        elif kind == "출력" and pending_input is not None:
            cases.append({"stdin": pending_input, "stdout": text})
            pending_input = None
    return cases


def algorithm_cases(html_text: str, params: list[str], interface: str = "function") -> list[dict[str, Any]]:
    if interface == "stdio":
        return stdio_cases(html_text)
    section = io_section(html_text)
    if not section:
        return []
    tables = parse_tables(section)
    if not tables:
        return _prose_cases(section, params)
    if tables[0]["headers"][:2] == ["매개변수", "값"]:
        cases = []
        for table in tables:
            if table["headers"][:2] != ["매개변수", "값"]:
                continue
            parsed = _transposed_case(table, params)
            if parsed:
                cases.append(parsed)
        return cases
    return _row_cases(tables[0], params)


def _table_names(html_text: str) -> list[str]:
    names = re.findall(r"<code>([A-Z][A-Z0-9_]*)</code>\s*테이블", html_text)
    seen: list[str] = []
    for name in names:
        if name not in seen:
            seen.append(name)
    return seen


def database_payload(html_text: str) -> dict[str, Any]:
    tables = parse_tables(html_text)
    schemas: list[dict[str, Any]] = []
    schema_index = 0
    names = _table_names(html_text)
    for table in tables:
        if not _is_schema_table(table["headers"]):
            continue
        name = names[schema_index] if schema_index < len(names) else f"TABLE_{schema_index + 1}"
        schema_index += 1
        columns = []
        name_idx = next((i for i, h in enumerate(table["headers"]) if re.sub(r"\s+", "", h).lower() in {"name", "columnname", "컬럼명"}), 0)
        type_idx = next((i for i, h in enumerate(table["headers"]) if re.sub(r"\s+", "", h).lower() in {"type", "타입"}), 1)
        null_idx = next((i for i, h in enumerate(table["headers"]) if "null" in h.lower()), len(table["headers"]) - 1)
        for row in table["rows"]:
            if len(row) <= max(name_idx, type_idx, null_idx):
                continue
            nullable_raw = row[null_idx].upper()
            columns.append(
                {
                    "name": row[name_idx],
                    "type": row[type_idx],
                    "nullable": nullable_raw not in {"FALSE", "N", "NO"},
                }
            )
        schemas.append({"name": name, "columns": columns})

    example_match = re.search(r"<h5>\s*예시\s*</h5>(.*)", html_text, flags=re.S)
    if example_match:
        source_tables = parse_tables(example_match.group(1))
    else:
        source_tables = [table for table in tables if not _is_schema_table(table["headers"])]
    data_tables = [table for table in source_tables if not _is_schema_table(table["headers"])]

    tables_data: dict[str, Any] = {}
    expected = None
    schema_by_cols = {tuple(schema["columns"][i]["name"] for i in range(len(schema["columns"]))): schema["name"] for schema in schemas}

    for table in data_tables:
        header_key = tuple(table["headers"])
        rows = [[parse_cell(cell) for cell in row] for row in table["rows"]]
        if header_key in schema_by_cols:
            tables_data[schema_by_cols[header_key]] = {
                "columns": list(table["headers"]),
                "rows": rows,
            }
        else:
            expected = {"columns": list(table["headers"]), "rows": rows}

    if expected is None and data_tables:
        last = data_tables[-1]
        expected = {
            "columns": list(last["headers"]),
            "rows": [[parse_cell(cell) for cell in row] for row in last["rows"]],
        }

    if not tables_data and expected and schemas:
        schema = schemas[0]
        schema_cols = [column["name"] for column in schema["columns"]]
        col_index = {name: i for i, name in enumerate(expected["columns"])}
        padded = []
        for row in expected["rows"]:
            padded.append([row[col_index[col]] if col in col_index else None for col in schema_cols])
        tables_data[schema["name"]] = {"columns": schema_cols, "rows": padded}

    cases = []
    if tables_data and expected:
        cases.append({"tables": tables_data, "expected": expected})
    return {"schemas": schemas, "cases": cases}


def values_equal(actual: Any, expected: Any) -> bool:
    if isinstance(actual, float) or isinstance(expected, float):
        try:
            return abs(float(actual) - float(expected)) < 1e-5
        except (TypeError, ValueError):
            return False
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return False
        return all(values_equal(left, right) for left, right in zip(actual, expected))
    return actual == expected


def is_starter_solution(path: Path, starter: str) -> bool:
    if not path.exists():
        return True
    current = path.read_text(encoding="utf-8").strip()
    return current == starter.strip()


def load_module(path: Path):
    spec = importlib.util.spec_from_file_location(f"pg_{path.parent.name}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sqlite_type(mysql_type: str) -> str:
    upper = mysql_type.upper()
    if any(token in upper for token in ("INT",)):
        return "INTEGER"
    if any(token in upper for token in ("FLOAT", "DOUBLE", "DEC", "NUMERIC")):
        return "REAL"
    return "TEXT"


def run_sql_case(sql: str, schemas: list[dict[str, Any]], case: dict[str, Any]) -> list[tuple]:
    conn = sqlite3.connect(":memory:")
    try:
        for schema in schemas:
            cols = []
            for column in schema["columns"]:
                cols.append(f'"{column["name"]}" {sqlite_type(column["type"])}')
            conn.execute(f'CREATE TABLE "{schema["name"]}" ({", ".join(cols)})')
        for table_name, payload in case["tables"].items():
            placeholders = ",".join("?" * len(payload["columns"]))
            col_sql = ",".join(f'"{name}"' for name in payload["columns"])
            conn.executemany(
                f'INSERT INTO "{table_name}" ({col_sql}) VALUES ({placeholders})',
                [tuple(row) for row in payload["rows"]],
            )
        translated = translate_mysql(sql)
        cursor = conn.execute(translated)
        return cursor.fetchall()
    finally:
        conn.close()


def translate_mysql(sql: str) -> str:
    text = sql.strip().rstrip(";")
    text = re.sub(r"\bIFNULL\s*\(", "COALESCE(", text, flags=re.I)
    text = re.sub(r"\bIF\s*\(", "IIF(", text, flags=re.I)
    return text


def dump_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def iter_problem_dirs(root: Path):
    for tests_path in sorted(root.glob("*/tests.json")):
        yield tests_path.parent, json.loads(tests_path.read_text(encoding="utf-8"))


def format_exc() -> str:
    return traceback.format_exc().strip().splitlines()[-1]
