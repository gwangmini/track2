"""문제 1 상품 목록 — 회귀 테스트(지킬 기능: 고치기 전후 모두 통과). 검증 기준: harness/CONTRACT-1.md"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)
ROW_COUNT = re.compile(r'id="row-count">\s*(.*?)\s*</span>', re.S)


class ListTestCase(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def html(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return response.content.decode("utf-8")

    def rows(self, url="/products/"):
        return read_rows(self.html(url))

    def cell(self, product, column):
        return by_name(self.rows())[product.name][column]

    def detail_rating(self, product):
        found = DETAIL_RATING.search(self.html(f"/products/{product.slug}/"))
        self.assertIsNotNone(found, "상품 상세에 리뷰 머리가 없다")
        return " ".join(found.group(1).split())

    def check(self, expected, actual):
        self.assertEqual(actual, expected, f"규칙 「{expected}」, 화면 「{actual}」")


class ActiveProductTest(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        selling = [f"판매 {n}" for n in "가나다라마"]
        for name in selling:
            make_product(name, self.cake)
        make_product("중지 상품", self.cake, is_active=False)
        for url in ["/products/", "/products/?category=cake"]:
            with self.subTest(url=url):
                self.check(selling, names(self.rows(url)))


class OrderTest(ListTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_product_name(self):
        # 표시 순서가 뒤인 종류를 상품보다 먼저 쓰고, 이름순(식빵 < 케이크)과도 반대로 둔다
        bread = make_category("식빵", "bread", display_order=2)
        make_product("우유 식빵", bread)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        self.check(["녹차 롤", "호두 롤", "우유 식빵"], names(self.rows()))


class IngredientTest(ListTestCase):
    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_all_shown_in_name_order(self):
        product = make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        self.check("밀가루, 버터, 호두", self.cell(product, "ingredients"))

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_fourth_ingredient_is_folded(self):
        product = make_product("재료 넷", self.cake, ingredients=["호두", "버터", "밀가루", "달걀"])
        self.check("달걀, 밀가루, 버터 외 1개", self.cell(product, "ingredients"))

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_each_product_counts_its_own_ingredients(self):
        five = make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        two = make_product("재료 둘", self.cake, ingredients=["설탕", "버터"])
        self.check("달걀, 밀가루, 버터 외 2개", self.cell(five, "ingredients"))
        self.check("버터, 설탕", self.cell(two, "ingredients"))


class StockTest(ListTestCase):
    def setUp(self):
        super().setUp()
        self.main = make_store("본점")
        self.gangnam = make_store("강남점")
        self.closed = make_store("수원점", is_open=False)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_zero_is_soldout_and_one_is_shown(self):
        none_left = make_product("0개", self.cake, stocks=[(self.main, 0)])
        one_left = make_product("1개", self.cake, stocks=[(self.main, 1)])
        no_stock_row = make_product("재고 기록 없음", self.cake)
        self.check("품절", self.cell(none_left, "stock"))
        self.check("1개", self.cell(one_left, "stock"))
        self.check("품절", self.cell(no_stock_row, "stock"))

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_open_stores_are_summed(self):
        # 리뷰가 여러 개여도 재고 합계는 그대로여야 한다
        product = make_product(
            "합산", self.cake, stocks=[(self.main, 3), (self.gangnam, 4), (self.closed, 10)], reviews=[4, 5, 3]
        )
        self.check("7개", self.cell(product, "stock"))

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_only_in_closed_store_is_soldout(self):
        product = make_product("휴업만", self.cake, stocks=[(self.closed, 5)])
        self.check("품절", self.cell(product, "stock"))


class RatingTest(ListTestCase):
    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_without_hidden_rounds_half_up(self):
        product = make_product("평균 4.25", self.cake, reviews=[4, 4, 5, 4, (1, True)])
        self.check("4.3 (4)", self.cell(product, "rating"))

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_average_below_half_rounds_down(self):
        product = make_product("평균 4.24", self.cake, reviews=[4] * 19 + [5] * 6)
        self.check("4.2 (25)", self.cell(product, "rating"))

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_one_review_and_no_visible_review(self):
        one = make_product("리뷰 하나", self.cake, reviews=[5])
        none = make_product("리뷰 없는 상품", self.cake)
        hidden_only = make_product("숨김만", self.cake, reviews=[(5, True)])
        self.check("5.0 (1)", self.cell(one, "rating"))
        self.check("리뷰 없음", self.cell(none, "rating"))
        self.check("리뷰 없음", self.cell(hidden_only, "rating"))


class LinkTest(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_its_detail(self):
        products = [make_product(name, self.cake, slug=slug) for name, slug in [("호두 롤", "cake-001"), ("녹차 롤", "cake-002")]]
        rows = by_name(self.rows())
        for product in products:
            with self.subTest(product=product.name):
                href = rows[product.name]["href"]
                self.check(f"/products/{product.slug}/", href)
                self.assertIn(f'<h1 id="product-name">{product.name}</h1>', self.html(href))


class FreshnessTest(ListTestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_is_visible_on_next_request(self):
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("변경", self.cake, stocks=[(main, 3), (gangnam, 4)])
        self.check("7개", self.cell(product, "stock"))  # 바꾸기 전에 한 번 연다
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.check("12개", self.cell(product, "stock"))

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_is_visible_on_next_request(self):
        product = make_product("리뷰 변경", self.cake, reviews=[4])
        self.check("4.0 (1)", self.cell(product, "rating"))  # 바꾸기 전에 한 번 연다
        added = Review.objects.create(product=product, rating=5)
        self.check("4.5 (2)", self.cell(product, "rating"))
        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        self.check("4.0 (1)", self.cell(product, "rating"))


class CategoryFilterTest(ListTestCase):
    # 종류를 골라 그 종류의 상품만 볼 수 있다
    def test_r8_only_selected_category_is_listed(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("호두 롤", self.cake)
        make_product("녹차 롤", self.cake)
        make_product("우유 식빵", bread)
        self.check(["녹차 롤", "호두 롤"], names(self.rows("/products/?category=cake")))
        self.check(["우유 식빵"], names(self.rows("/products/?category=bread")))

    # 종류를 골라 그 종류의 상품만 볼 수 있다
    def test_r8_unknown_category_is_not_found(self):
        self.assertEqual(self.client.get("/products/?category=none").status_code, 404)


class RowCountTest(ListTestCase):
    def count_text(self, url):
        return ROW_COUNT.search(self.html(url)).group(1)

    # 제목 옆에 목록의 상품 수가 「N개」로 보인다
    def test_r9_count_of_listed_products(self):
        bread = make_category("식빵", "bread", display_order=2)
        for n in range(4):
            make_product(f"케이크 {n}", self.cake)
        make_product("식빵 1", bread)
        make_product("중지 상품", self.cake, is_active=False)
        self.check("5개", self.count_text("/products/"))
        self.check("4개", self.count_text("/products/?category=cake"))


class MemberPriceTest(ListTestCase):
    # 골드 등급이면 목록에 골드 회원가가 보인다
    def test_r10_gold_price_column(self):
        cut = make_product("끝자리 버림", self.cake, price=4350)
        even = make_product("버림 없음", self.cake, price=4000)
        self.assertNotIn("member_price", by_name(self.rows())[cut.name], "일반 등급에 회원가 칸이 있다")
        self.client.post("/member/tier/", {"tier": "gold"})
        self.check("3,910원", self.cell(cut, "member_price"))
        self.check("3,600원", self.cell(even, "member_price"))
        self.check("4,350원", self.cell(cut, "price"))


class DetailRatingTest(ListTestCase):
    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r11_detail_rating_matches_list(self):
        product = make_product("평균 4.25", self.cake, reviews=[4, 4, 5, 4, (1, True)])
        self.check("4.3 (4)", self.detail_rating(product))
        self.check("4.3 (4)", self.cell(product, "rating"))

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r11_detail_without_visible_review(self):
        none = make_product("리뷰 없는 상품", self.cake)
        hidden_only = make_product("숨김만", self.cake, reviews=[(5, True)])
        self.check("리뷰 없음", self.detail_rating(none))
        self.check("리뷰 없음", self.detail_rating(hidden_only))
