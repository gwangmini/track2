"""문제 2 재현 테스트: 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다."""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


def make_walnut_campagne():
    bread = make_category("식빵", "bread")
    return make_product("호두 깜빠뉴", bread, price=4350, slug="walnut-campagne")


class CartPriceTest(TestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_equals_detail_price(self):
        item = make_walnut_campagne()  # Given
        seen = screen_prices(self.client, item.slug, quantity=2, tier="gold")  # When
        self.assertEqual(  # Then
            [seen[k] for k in ("detail", "cart_unit", "cart_total", "order_total")],
            ["3,910원", "3,910원", "7,820원", "7,820원"],
            f"규칙: 단가 3,910원 · 합계 7,820원 / 화면: 상세 {seen['detail']} · 장바구니 {seen['cart_unit']}, "
            f"{seen['cart_total']} · 주문 {seen['order_total']}",
        )


class FollowSettingTest(TestCase):
    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_all_screens_follow_the_rate_setting(self):
        item = make_walnut_campagne()  # Given
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, item.slug, quantity=2, tier="gold")  # When
        report = follow_report(seen)
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, 5, f"규칙(15%): 3,690원 · 「골드 회원 15% 할인」 / {describe_follow(report)}")  # Then


class SingleSourceTest(TestCase):
    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_in_one_place_without_literals(self):
        found = source_report()  # Given · When
        counts = (len(found["setting_reads"]), len(found["literals"]))
        self.assertEqual(counts, (1, 0), f"규칙: 설정 참조 1곳 · 하드코딩 0곳 / 코드: {found}")  # Then
