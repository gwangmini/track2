"""문제 3 회귀 테스트 — 지킬 기능. 검증 기준: harness/CONTRACT-3.md"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."
STORE_LABEL = "본점 (08:00~20:00, 월요일 휴무)"


class PickupTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.bread = make_category("식빵", "bread")
        self.product = make_product("호두 깜빠뉴", self.bread, slug="walnut-campagne")

    def assert_reservation(self, expected, quantity, date, time, store=None):
        """화면 결과 문구와 늘어난 저장 수를 함께 확인한다(받으면 1건 · 1건, 거절하면 0건)."""
        before = saved_counts()
        result = reserve(self.client, store or self.store, self.product.slug, quantity, date, time)
        shown = DONE if result["ok"] else result["message"]
        added = {key: value - before[key] for key, value in saved_counts().items()}
        saved = 1 if expected == DONE else 0
        self.assertEqual(
            (shown, added), (expected, {"reservations": saved, "notifications": saved}),
            f"{date} {time} {quantity}개: 규칙 「{expected}」 / 화면 「{result['message']}」",
        )


class AcceptTest(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_saves_reservation_and_notification(self):
        with frozen_now(NOW):
            # Given: setUp의 본점 · 호두 깜빠뉴
            result = reserve(self.client, self.store, self.product.slug, 2, "2026-12-02", "11:00")  # When
            # Then
            self.assertRegex(result["message"], r"^예약 완료: 확인 번호 P\d{5}$")
            self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})


class OpenHoursTest(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_open_hours_boundaries(self):
        with frozen_now(NOW):
            for time, expected in [("19:30", DONE), ("19:31", MSG_HOURS), ("08:00", DONE), ("07:59", MSG_HOURS)]:
                with self.subTest(time=time):  # Given
                    self.assert_reservation(expected, 1, "2026-12-02", time)  # When · Then


class LeadTimeTest(PickupTestCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_two_hours_lead(self):
        with frozen_now(NOW):
            for time, expected in [("16:00", DONE), ("15:59", MSG_LEAD)]:
                with self.subTest(time=time):  # Given
                    self.assert_reservation(expected, 1, "2026-12-01", time)  # When · Then


class MaxDaysTest(PickupTestCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_seven_days(self):
        with frozen_now(NOW):
            for date, expected in [("2026-12-08", DONE), ("2026-12-09", MSG_DAYS)]:
                with self.subTest(date=date):  # Given
                    self.assert_reservation(expected, 1, date, "11:00")  # When · Then


class QuantityTest(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_range(self):
        with frozen_now(NOW):
            for quantity, expected in [(1, DONE), (10, DONE), (0, MSG_QUANTITY), (11, MSG_QUANTITY)]:
                with self.subTest(quantity=quantity):  # Given
                    self.assert_reservation(expected, quantity, "2026-12-02", "11:00")  # When · Then


class DailyLimitTest(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_limit(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        with frozen_now(NOW):
            for date, quantity, expected in [("2026-12-02", 2, DONE), ("2026-12-03", 3, MSG_OVER)]:
                with self.subTest(quantity=quantity):
                    self.assert_reservation(DONE, 10, date, "12:00")  # Given
                    self.assert_reservation(expected, quantity, date, "12:00")  # When · Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_counts_only_same_day_store_product(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        other_store = make_pickup_store("강남점", closed_weekday=6)
        other_product = make_product("우유 식빵", self.bread, slug="milk-bread")
        with frozen_now(NOW):
            # Given: 다른 날 · 다른 매장 · 다른 상품에 10개씩
            self.assert_reservation(DONE, 10, "2026-12-03", "12:00")
            self.assert_reservation(DONE, 10, "2026-12-02", "12:00", store=other_store)
            reserve(self.client, self.store, other_product.slug, 10, "2026-12-02", "12:00")
            self.assertEqual(saved_counts()["reservations"], 3)
            self.assert_reservation(DONE, 10, "2026-12-02", "12:00")  # When · Then


class PriorityTest(PickupTestCase):
    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_quantity_first(self):
        with frozen_now(NOW):
            # Given: 수량 11개 + 8일째 + 07:59
            self.assert_reservation(MSG_QUANTITY, 11, "2026-12-09", "07:59")  # When · Then

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-002
    def test_prio_order_of_later_rules(self):
        rows = [  # (어긴 규칙, 날짜, 시각, 그 시각에 이미 있는 수량, 먼저 보일 안내)
            ("날짜 > 영업시간", "2026-12-09", "07:59", 0, MSG_DAYS),
            ("영업시간 > 2시간", "2026-12-01", "07:59", 0, MSG_HOURS),
            ("2시간 > 한도", "2026-12-01", "15:00", 20, MSG_LEAD),
            ("영업시간 > 한도", "2026-12-02", "19:31", 20, MSG_HOURS),
        ]
        with frozen_now(NOW):
            for rules, date, time, prior, expected in rows:
                with self.subTest(rules=rules):
                    if prior:  # Given: 화면으로는 만들 수 없는 시각의 예약이라 직접 저장한다
                        Reservation.objects.create(store=self.store, product=self.product, quantity=prior,
                                                   pickup_at=at(f"{date} {time}"), created_at=at(NOW))
                    self.assert_reservation(expected, 2, date, time)  # When · Then


class StatusTableTest(PickupTestCase):
    def status_rows(self):
        """「예약 현황」 표의 행: [날짜, 매장, 상품, 예약 합계, 하루 한도, 상태] (제공 도구에는 이 표를 읽는 함수가 없다)."""
        html = self.client.get("/reservations/new/").content.decode("utf-8")
        table = html.split('id="reservation-status"', 1)[1].split("</table>", 1)[0]
        rows = []
        for row in re.findall(r"<tr>(.*?)</tr>", table, flags=re.S):
            cells = re.findall(r'<td[^>]*data-col="[^"]+"[^>]*>(.*?)</td>', row, flags=re.S)
            if cells:
                rows.append([re.sub(r"<[^>]+>", "", cell).strip() for cell in cells])
        return rows

    # 기능: 「예약 현황」 표에 픽업 날짜 · 매장 · 상품별 예약 합계, 하루 한도, 상태가 보인다 (STAT) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_stat_totals_per_pickup_date(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        with frozen_now(NOW):
            self.assertEqual(self.status_rows(), [])
            # Given: 같은 날 두 시각 · 다른 날 하나 · 거절되는 요청 하나
            self.assert_reservation(DONE, 2, "2026-12-02", "08:00")
            self.assert_reservation(DONE, 3, "2026-12-02", "11:00")
            self.assert_reservation(DONE, 4, "2026-12-03", "11:00")
            self.assert_reservation(MSG_QUANTITY, 11, "2026-12-02", "11:00")
            seen = self.status_rows()  # When
            # Then
            self.assertEqual(seen, [
                ["12-02(수)", STORE_LABEL, "호두 깜빠뉴", "5개", "12개", "정상"],
                ["12-03(목)", STORE_LABEL, "호두 깜빠뉴", "4개", "12개", "정상"],
            ])

    # 기능: 「예약 현황」 표에 픽업 날짜 · 매장 · 상품별 예약 합계, 하루 한도, 상태가 보인다 (STAT) · F-PICKUP-010 · T-PICKUP-010-FUNC-002
    def test_stat_over_limit_state(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        for date, total, state in [("2026-12-02", 12, "정상"), ("2026-12-03", 13, "한도 초과")]:
            with self.subTest(total=total):
                Reservation.objects.create(store=self.store, product=self.product, quantity=total,  # Given
                                           pickup_at=at(f"{date} 11:00"), created_at=at(NOW))
                with frozen_now(NOW):
                    seen = self.status_rows()  # When
                self.assertEqual(seen[-1][3:], [f"{total}개", "12개", state])  # Then
