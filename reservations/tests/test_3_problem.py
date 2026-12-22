"""문제 3 재현 테스트 — 고치기 전에는 실패가 정상. 검증 기준: harness/CONTRACT-3.md"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"  # 화요일
DONE = "예약 완료"
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


def closed_message(weekday, store="본점"):
    return f"선택한 날({weekday}요일)은 {store} 휴무일입니다."


class PickupProblemTestCase(TestCase):
    def setUp(self):
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        self.product = make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug="walnut-campagne")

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


class ClosedWeekdayTest(PickupProblemTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_monday_closed_and_sunday_open(self):
        with frozen_now(NOW):
            for date, expected in [("2026-12-07", closed_message("월")), ("2026-12-06", DONE)]:
                with self.subTest(date=date):  # Given
                    self.assert_reservation(expected, 2, date, "11:00")  # When · Then

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_store_closed_on_sunday(self):
        store = make_pickup_store("강남점", closed_weekday=6)  # Given
        with frozen_now(NOW):
            for date, expected in [("2026-12-06", closed_message("일", "강남점")), ("2026-12-05", DONE)]:
                with self.subTest(date=date):
                    self.assert_reservation(expected, 2, date, "11:00", store=store)  # When · Then

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_closed_day_keeps_message_priority(self):
        tuesday_store = make_pickup_store("판교점", closed_weekday=1)
        rows = [  # (어긴 규칙, 매장, 날짜, 시각, 수량, 그 시각에 이미 있는 수량, 먼저 보일 안내)
            ("수량 > 휴무", self.store, "2026-12-07", "11:00", 11, 0, MSG_QUANTITY),
            ("날짜 > 휴무", self.store, "2026-11-30", "11:00", 2, 0, MSG_DAYS),
            ("휴무 > 영업시간", self.store, "2026-12-07", "07:59", 2, 0, closed_message("월")),
            ("휴무 > 2시간", tuesday_store, "2026-12-01", "15:00", 2, 0, closed_message("화", "판교점")),
            ("휴무 > 한도", self.store, "2026-12-07", "11:00", 2, 20, closed_message("월")),
            ("일요일은 휴무가 아니라 영업시간", self.store, "2026-12-06", "07:59", 2, 0, MSG_HOURS),
        ]
        with frozen_now(NOW):
            for rules, store, date, time, quantity, prior, expected in rows:
                with self.subTest(rules=rules):
                    if prior:  # Given: 휴무일 예약은 화면으로 만들 수 없어야 하므로 직접 저장한다
                        Reservation.objects.create(store=store, product=self.product, quantity=prior,
                                                   pickup_at=at(f"{date} {time}"), created_at=at(NOW))
                    self.assert_reservation(expected, quantity, date, time, store=store)  # When · Then


class DailyTotalTest(PickupProblemTestCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_total_across_times(self):
        DailyCapacity.objects.create(store=self.store, product=self.product, daily_limit=12)
        rows = [  # (날짜, 먼저 있던 예약 [(시각, 수량)], 12:00에 예약할 수량, 정답)
            ("2026-12-02", [("11:00", 10)], 3, MSG_OVER),
            ("2026-12-03", [("11:00", 10)], 2, DONE),
            ("2026-12-04", [("08:00", 10)], 3, MSG_OVER),  # UTC로는 전날인 시각
            ("2026-12-05", [("08:00", 6), ("19:30", 4)], 3, MSG_OVER),
        ]
        with frozen_now(NOW):
            for date, priors, quantity, expected in rows:
                with self.subTest(date=date, quantity=quantity):
                    for time, prior in priors:  # Given
                        self.assert_reservation(DONE, prior, date, time)
                    self.assert_reservation(expected, quantity, date, "12:00")  # When · Then
