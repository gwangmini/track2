"""ID 검사 공통 로직: notes/FEATURE_MAP.md와 테스트 주석의 ID가 서로 맞는지 본다. 규칙: CLAUDE.md 「ID 규칙」."""

import ast
import re
from pathlib import Path

APP = Path(__file__).resolve().parent.parent.parent
FEATURE_MAP = APP / "notes" / "FEATURE_MAP.md"
DOMAIN = r"(?:CATALOG|PRICING|PICKUP|COMMON)"
FEATURE_ID = re.compile(rf"F-({DOMAIN})-(?!000)(\d{{3}})")
TEST_ID = re.compile(rf"T-({DOMAIN})-(?!000)(\d{{3}})-(?:FUNC|REG|INT|PERF)-(?!000)\d{{3}}")
ANY_ID = re.compile(r"\b[FT]-[A-Z]+-[\w-]+")
TEST_ENTRY = re.compile(r"(\S+) → `([\w.]+)`")
# 문제 1의 테스트는 베이스라인 뒤라 주석에 ID가 없다
COMMENT_EXEMPT = ("test_1_features", "test_1_problem")


def parse_map(text):
    """(행 목록, 읽지 못한 곳). 한 행: {"id", "tests": [(테스트 ID, 라벨)]}"""
    rows, errors = [], []
    for line in text.splitlines():
        if not line.startswith("| F-"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 5:
            errors.append(f"{cells[0]}: 칸이 5개가 아니다")
            continue
        tests = []
        for entry in filter(None, (part.strip() for part in cells[3].split("<br>"))):
            found = TEST_ENTRY.fullmatch(entry)
            if found:
                tests.append(found.groups())
            else:
                errors.append(f"{cells[0]}: 테스트 칸을 읽지 못함 「{entry}」")
        rows.append({"id": cells[0], "tests": tests})
    return rows, errors


def map_errors(rows):
    """매핑 안의 ID 형식 · 중복 · 기능 ID와 테스트 ID의 짝."""
    errors, features, tests = [], set(), set()
    for row in rows:
        feature = FEATURE_ID.fullmatch(row["id"])
        if not feature:
            errors.append(f"{row['id']}: 기능 ID 형식이 아니다")
        if row["id"] in features:
            errors.append(f"{row['id']}: 기능 ID 중복")
        features.add(row["id"])
        for test_id, _ in row["tests"]:
            found = TEST_ID.fullmatch(test_id)
            if not found:
                errors.append(f"{test_id}: 테스트 ID 형식이 아니다")
            elif feature and found.groups() != feature.groups():
                errors.append(f"{test_id}: 기능 {row['id']}의 도메인 · 번호와 다르다")
            if test_id in tests:
                errors.append(f"{test_id}: 테스트 ID 중복")
            tests.add(test_id)
    return errors


def test_comments(module, source):
    """{테스트 라벨: 바로 위 주석 한 줄(없으면 빈 글)}"""
    lines = source.splitlines()
    found = {}
    for node in ast.parse(source).body:
        if not isinstance(node, ast.ClassDef):
            continue
        for item in node.body:
            if isinstance(item, ast.FunctionDef) and item.name.startswith("test"):
                first = min([item.lineno, *(d.lineno for d in item.decorator_list)])
                above = lines[first - 2].strip()
                found[f"{module}.{node.name}.{item.name}"] = above if above.startswith("#") else ""
    return found


def label_errors(rows, comments):
    """매핑에 적힌 테스트가 실제로 있는가."""
    return [f"{test_id}: 매핑에 적힌 테스트가 없다 「{label}」"
            for row in rows for test_id, label in row["tests"] if label not in comments]


def comment_errors(rows, comments):
    """주석 끝의 ID와 매핑이 같은가. 테스트 칸이 빈 행의 ID는 건너뛴다."""
    empty = {row["id"] for row in rows if not row["tests"]}
    errors = []
    for label, comment in comments.items():
        written = set(ANY_ID.findall(comment))
        mapped = set()
        for row in rows:
            for test_id, mapped_label in row["tests"]:
                if mapped_label == label:
                    mapped |= {row["id"], test_id}
        if not written:
            errors.append(f"{label}: 바로 위 주석에 ID가 없다")
            continue
        if any(feature in written for feature in empty):
            continue
        if written != mapped:
            errors.append(f"{label}: 주석 {sorted(written)} ≠ 매핑 {sorted(mapped)}")
        elif not comment.endswith(tuple(written)):
            errors.append(f"{label}: ID가 주석 끝에 있지 않다")
    return errors


def read_tests(pattern="test_*.py"):
    """두 앱의 테스트 파일에서 {라벨: 주석}. ID 검사 파일은 뺀다."""
    comments = {}
    for app in ("catalog", "reservations"):
        for path in sorted((APP / app / "tests").glob(pattern)):
            if not path.stem.endswith("_ids"):
                comments.update(test_comments(f"{app}.tests.{path.stem}", path.read_text(encoding="utf-8")))
    return comments


class IdChecks:
    """test_N_ids.py가 SimpleTestCase와 함께 상속한다. problem = 주석을 확인할 문제 번호."""

    problem = None

    def test_feature_map_ids_are_valid_and_unique(self):
        rows, unreadable = parse_map(FEATURE_MAP.read_text(encoding="utf-8"))
        self.assertTrue(rows, "매핑에 행이 없다")
        self.assertEqual(unreadable + map_errors(rows), [])

    def test_feature_map_matches_tests(self):
        rows, _ = parse_map(FEATURE_MAP.read_text(encoding="utf-8"))
        own = {label: comment for label, comment in read_tests(f"test_{self.problem}_*.py").items()
               if label.split(".")[2] not in COMMENT_EXEMPT}
        self.assertEqual(label_errors(rows, read_tests()) + comment_errors(rows, own), [])
