"""ID 검사(문제 2): 매핑의 ID 형식 · 중복, 매핑과 테스트 주석의 어긋남."""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks, comment_errors, label_errors, map_errors, parse_map


class IdTest(IdChecks, SimpleTestCase):
    problem = 2


class CheckerTest(SimpleTestCase):
    """검사 자체가 어긋난 곳을 잡는지 본다."""

    ROW = "| F-PRICING-001 | 기능 | 코드 | T-PRICING-001-FUNC-001 → `a.tests.m.C.test_x` | 문제 2 P1 |"

    def test_bad_format_and_duplicates_are_reported(self):
        rows, _ = parse_map(f"{self.ROW}\n{self.ROW}\n| F-PRICE-1 | 기능 | 코드 |  | - |")
        found = " / ".join(map_errors(rows))
        for expected in ["기능 ID 중복", "테스트 ID 중복", "F-PRICE-1: 기능 ID 형식"]:
            self.assertIn(expected, found)

    def test_mismatch_is_reported_and_empty_rows_are_skipped(self):
        rows, _ = parse_map(self.ROW + "\n| F-PRICING-002 | 기능 | 코드 |  | - |")
        good = "# 기능: 가 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001"
        self.assertEqual(comment_errors(rows, {"a.tests.m.C.test_x": good}), [])
        self.assertEqual(comment_errors(rows, {"a.tests.m.C.test_y": "# F-PRICING-002 · T-PRICING-002-FUNC-001"}), [])
        self.assertTrue(comment_errors(rows, {"a.tests.m.C.test_x": good.replace("001-FUNC-001", "001-FUNC-002")}))
        self.assertTrue(comment_errors(rows, {"a.tests.m.C.test_x": "# 기능: 가"}))
        self.assertTrue(label_errors(rows, {}))
