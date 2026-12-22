"""문제 2 회귀 테스트: 회원가를 고친 뒤에도 그대로여야 하는 기능. 기대값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다."""

from django.test import TestCase

from catalog.models import Order, OrderLine
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


class BasicTierTest(TestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price(self):
        bread = make_category("식빵", "bread")  # Given
        campagne = make_product("호두 깜빠뉴", bread, price=4350)
        odd = make_product("끝자리 빵", bread, price=2995)
        every = ("list", "detail", "cart_unit", "cart_line", "cart_total", "order_unit", "order_total", "banner")
        gold = ("list", "detail", "order_unit")  # 골드 장바구니 단가는 C1이 확인한다
        rows = [  # 데이터셋 한 줄 = 한 행: (상품, 등급, 수량, 확인할 곳, 정답)
            (campagne, "basic", 1, every, ["4,350원"] * 7 + [""]),
            (campagne, "gold", 1, gold, ["3,910원"] * 3),
            (odd, "basic", 3, every,
             ["2,995원", "2,995원", "2,995원", "8,985원", "8,985원", "2,995원", "8,985원", ""]),
        ]
        for item, tier, quantity, keys, expected in rows:
            with self.subTest(price=item.price, tier=tier, quantity=quantity):
                seen = screen_prices(self.client, item.slug, quantity=quantity, tier=tier)  # When
                self.assertEqual([seen[k] for k in keys], expected, f"규칙 {expected} / 화면 {seen}")  # Then


class GoldPriceTest(TestCase):
    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_drops_under_ten_won(self):
        bread = make_category("식빵", "bread")  # Given
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:  # 데이터셋 한 줄 = 한 행
            with self.subTest(price=price):
                item = make_product(f"빵 {price}", bread, price=price)  # Given
                seen = screen_prices(self.client, item.slug, quantity=1, tier="gold")  # When
                self.assertEqual([seen[k] for k in ("list", "detail", "order_unit")], [expected] * 3)  # Then


class LineAndTotalTest(TestCase):
    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_order_line_and_total(self):
        bread = make_category("식빵", "bread")  # Given
        campagne = make_product("호두 깜빠뉴", bread, price=4350)  # 골드 3,910원
        loaf = make_product("우유 식빵", bread, price=5000)  # 골드 4,500원
        set_tier(self.client, "gold")
        rows = [  # 데이터셋 한 줄 = 한 행: (담을 것, 확인할 곳, 정답)
            ([(campagne, 2)], "line", "7,820원"),
            ([(campagne, 2), (loaf, 1)], "total", "12,320원"),
        ]
        for picks, where, expected in rows:
            with self.subTest(where=where, expected=expected):
                for item, quantity in picks:  # When
                    self.client.post(f"/cart/add/{item.slug}/", {"quantity": quantity})
                page = self.client.post("/order/", follow=True).content.decode("utf-8")
                lines = {row["slug"]: row["line_total"] for row in _rows(page, "data-line")}
                seen = lines.get(campagne.slug) if where == "line" else _text(page, "order-total")
                self.assertEqual(seen, expected, f"규칙 {expected} / 화면 {seen}")  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_cart_line_and_total(self):
        bread = make_category("식빵", "bread")  # Given
        loaf = make_product("우유 식빵", bread, price=5000)  # 골드 4,500원
        roll = make_product("모닝 롤", bread, price=3000)  # 골드 2,700원
        set_tier(self.client, "gold")
        self.client.post(f"/cart/add/{loaf.slug}/", {"quantity": 2})  # When
        self.client.post(f"/cart/add/{roll.slug}/", {"quantity": 3})
        page = self.client.get("/cart/").content.decode("utf-8")
        lines = {row["slug"]: row["line_total"] for row in _rows(page, "data-line")}
        self.assertEqual(lines, {loaf.slug: "9,000원", roll.slug: "8,100원"})  # Then
        self.assertEqual(_text(page, "cart-total"), "17,100원")


class BannerTest(TestCase):
    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        bread = make_category("식빵", "bread")  # Given
        item = make_product("호두 깜빠뉴", bread, price=4350)
        for tier, banner, price in [("gold", "골드 회원 10% 할인", "3,910원")]:  # 데이터셋 한 줄 = 한 행
            with self.subTest(tier=tier):
                seen = screen_prices(self.client, item.slug, quantity=1, tier=tier)  # When
                others = [_text(self.client.get(url).content.decode("utf-8"), "member-banner")
                          for url in ("/", "/products/", "/cart/")]
                self.assertEqual([seen["banner"], *others], [banner] * 4)  # Then
                self.assertEqual(seen["detail"], price)


class OrderSaveTest(TestCase):
    # 기능: 주문하면 주문과 주문 줄이 저장되고 장바구니가 비워진다 (P5) · F-PRICING-009 · T-PRICING-009-FUNC-001
    def test_p5_order_is_saved_and_cart_is_emptied(self):
        bread = make_category("식빵", "bread")  # Given
        loaf = make_product("우유 식빵", bread, price=5000)
        roll = make_product("모닝 롤", bread, price=3000)
        set_tier(self.client, "gold")
        self.client.post(f"/cart/add/{loaf.slug}/", {"quantity": 2})
        self.client.post(f"/cart/add/{roll.slug}/", {"quantity": 1})
        self.client.post("/order/", follow=True)  # When
        cart = self.client.get("/cart/").content.decode("utf-8")
        self.assertEqual((Order.objects.count(), OrderLine.objects.count()), (1, 2))  # Then
        self.assertEqual(_text(cart, "cart-empty"), "장바구니가 비어 있습니다.")


class TierSelectTest(TestCase):
    # 기능: 머리글에서 고른 회원 등급이 적용된다 (P6) · F-COMMON-001 · T-COMMON-001-FUNC-001
    def test_p6_selected_tier_is_applied(self):
        bread = make_category("식빵", "bread")  # Given
        item = make_product("호두 깜빠뉴", bread, price=4350)
        rows = [("gold", "골드", "골드 회원 10% 할인", "3,910원"), ("basic", "일반", "", "4,350원")]
        for tier, label, banner, price in rows:  # 골드를 고른 뒤 다시 일반으로
            with self.subTest(tier=tier):
                set_tier(self.client, tier)  # When
                page = self.client.get(f"/products/{item.slug}/")
                html = page.content.decode("utf-8")
                self.assertContains(page, f'<option value="{tier}" selected>{label}</option>', html=True)  # Then
                self.assertEqual(_text(html, "member-banner"), banner)
                self.assertEqual(_text(html, "member-price") or _text(html, "list-price"), price)


class CartCountTest(TestCase):
    # 기능: 메뉴에 장바구니에 담은 개수가 보인다 (P7) · F-COMMON-002 · T-COMMON-002-FUNC-001
    def test_p7_menu_shows_cart_count(self):
        bread = make_category("식빵", "bread")  # Given
        loaf = make_product("우유 식빵", bread, price=5000)
        roll = make_product("모닝 롤", bread, price=3000)
        rows = [  # (누른 것, 보낸 값, 메뉴에 보일 글자)
            (None, {}, "장바구니 (0)"),
            (f"/cart/add/{loaf.slug}/", {"quantity": 2}, "장바구니 (2)"),
            (f"/cart/add/{roll.slug}/", {"quantity": 3}, "장바구니 (5)"),
            ("/cart/clear/", {}, "장바구니 (0)"),
        ]
        for url, data, expected in rows:
            with self.subTest(url=url):
                if url:
                    self.client.post(url, data)  # When
                seen = _text(self.client.get("/").content.decode("utf-8"), "nav-cart")
                self.assertEqual(seen, expected)  # Then
