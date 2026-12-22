# 문제 1 상품 목록 — 원인 분석

코드는 고치지 않았다. 아래 줄 번호는 분석 시점(태그 `start`) 기준이다.

## 1. 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `catalog/urls.py:9` | `/products/` → `views.product_list` |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품을 정렬해 넘긴다. 관련 데이터를 미리 읽지 않는다 |
| 템플릿 | `templates/catalog/product_list.html:18-28` | 상품마다 한 줄을 만들며 종류 · 재료 · 재고 · 별점을 읽는다 |
| 모델 | `catalog/models.py:50-72` | `ingredient_names` · `stock_total` · `rating_summary`가 부를 때마다 쿼리를 낸다 |

## 2. 원인

상품 한 줄마다 쿼리를 5번 낸다(N+1).

| 상품 1개마다 | 쓰는 곳 | 쿼리를 내는 곳 | 쿼리 수 |
|---|---|---|---|
| 종류 이름 | `product_list.html:20` | `product.category`를 처음 읽을 때(`views.py:29`에 `select_related` 없음) | 1 |
| 주요 재료 | `product_list.html:23` | `models.py:53` | 1 |
| 재고 | `product_list.html:24` (`with`로 한 번만 읽음) | `models.py:62` | 1 |
| 별점 | `product_list.html:27` (class 판단과 글자, **두 번** 읽음) | `models.py:68` | 2 |
| 합계 | | | **5** |

상품 수와 무관한 쿼리:

| 쿼리 | 위치 | 전체 | 종류 선택 |
|---|---|---|---|
| 상품 목록 | `product_list.html:5` `products\|length`(뒤의 `for`는 읽어 둔 결과를 쓴다) | 1 | 1 |
| 종류 필터와 상품 수 | `views.py:9-13`, `product_list.html:8` | 1 | 1 |
| 선택한 종류 | `views.py:33` | 0 | 1 |
| 합계 | | 2 | 3 |

회원 등급 · 장바구니는 서명 쿠키 세션이라 쿼리가 없다(`bakery/settings.py`의 `SESSION_ENGINE`, `catalog/context_processors.py`). 회원가 칸은 정가만으로 계산한다(`templatetags/member.py:14-18`).

### 잰 숫자와 대조

| 화면 | 코드로 계산 (상품 수 × 5 + 고정) | 측정 (`measure.py 1 --label repro`) | 같나 |
|---|---|---|---|
| 케이크 | 20 × 5 + 3 = 103 | 103 | 같다 |
| 식빵·하드빵 | 120 × 5 + 3 = 603 | 603 | 같다 |
| 전체 | 600 × 5 + 2 = 3,002 | 3,002 | 같다 |

세 화면 모두 정확히 맞으므로 쿼리 수의 원인으로 본다. 시간(274.8 → 6,412.2ms)이 쿼리 때문이라는 것은 **추측**이다. 쿼리 시간과 템플릿 시간을 나눠 재지 않았다.

## 3. 고치는 방법 두 가지

두 방법 모두 종류는 `select_related("category")`, 재료는 `prefetch_related`로 읽는다. 다른 점은 재고와 별점이다.

| 견줄 점 | A. 미리 읽어 Python에서 계산 | B. DB에서 집계(`annotate` + `Subquery`) |
|---|---|---|
| 재고 · 별점 | 영업 매장 재고와 보이는 리뷰를 `Prefetch`로 한 번에 읽고, 모델 속성이 읽어 둔 목록을 더한다 | 상품 쿼리에 재고 합계, 별점 합계, 리뷰 수를 서브쿼리로 붙이고, 모델 속성이 그 값을 쓴다 |
| 쿼리 수(계산, 측정 전) | 전체 5 · 종류 선택 6 | 전체 3 · 종류 선택 4 |
| 바꾸는 파일 | `views.py` · `models.py` | `views.py` · `models.py` |
| 화면 값 | 그대로. 반올림 코드를 그대로 쓴다 | 그대로. 단, 서브쿼리 대신 JOIN으로 집계하면 재고 합계가 리뷰 수만큼 부풀려진다 |
| 읽는 행 | 재고 · 리뷰 행을 모두 메모리에 읽는다(상품마다 재고 3~6행, 리뷰 0~6행: `catalog/seeding.py:114-117`) | 상품 행만 더 읽는다 |

### 추천: A

- 바꾸는 파일 수는 두 방법이 **같다**(2개). 파일 수로는 갈리지 않아, 코드가 단순하고 값이 틀릴 위험이 작은 A를 고른다.
- 지금 데이터(상품 600개)에서 A가 읽는 재고 · 리뷰는 수천 행이다. 리뷰가 아주 많아지면 B가 낫다.

### 파일 하나로는 안 되는 이유

- `views.py`만: 속성이 `self.ingredients.order_by(...)`, `self.stocks.filter(...)`를 직접 불러 미리 읽은 결과를 쓰지 않는다(`models.py:53, 62, 68`).
- `models.py`만: 여러 상품의 데이터를 한 번에 읽으려면 뷰의 queryset이 바뀌어야 한다.

### A로 고칠 때 지킬 것

- 미리 읽는 조건(영업 매장, 숨기지 않은 리뷰, 재료 가나다순)은 `models.py`의 queryset 메서드에 두고 `views.py`는 그것을 부른다. 업무 규칙이 한 파일에 모인다.
- 상품 상세는 미리 읽지 않고 `rating_summary`를 쓴다(`product_detail.html:21`). 속성은 읽어 둔 데이터가 없으면 지금처럼 쿼리해야 한다. 그래서 **목록과 상세가 다른 경로**를 타므로 테스트가 둘 다 확인해야 한다.
- 반올림(`ROUND_HALF_UP`)은 두 경로가 같은 코드를 쓴다.
- 페이지를 나누지 않는다(제약 1). 결과를 캐시하지 않는다(제약 2). `Prefetch`는 요청마다 다시 읽는다(R7).

### 파일을 고른 근거 (사용처 검색)

앱의 `.py` · `.html`을 검색했다. 검증 도구 `harness/`와 데이터를 만드는 코드(`seeding.py`, `tests/factories.py`)는 화면이 아니라서 표에서 뺐다.

| 검색한 것 | 나온 곳 | 판단 |
|---|---|---|
| `ingredient_names` | 정의 `models.py:52` · 사용 `product_list.html:23` | `models.py` 수정. 목록만 영향 |
| `stock_total` | 정의 `models.py:60` · 사용 `product_list.html:24` | `models.py` 수정. 목록만 영향 |
| `rating_summary` | 정의 `models.py:66` · 사용 `product_list.html:27`, `product_detail.html:21` | `models.py` 수정. 목록과 **상세** 영향 |
| `product_list` | 정의 `views.py:27` · 연결 `urls.py:9` · 나머지는 링크(`base.html:54`, `home.html:11·13`, `order_complete.html:20`, `product_detail.html:5`, `product_list.html:7·9`) | `views.py` 수정. 주소가 그대로라 링크는 영향 없음 |
| `.ingredients` · `.stocks` · `.reviews` | `models.py:54·62·68` · `shop_views.py:24-26` | 상세는 자체 쿼리라 수정하지 않음 |
| `category.name`(상품의 종류) | `product_list.html:20` · `product_detail.html:8` · `reservations/new.html:15` | 목록은 뷰의 `select_related`로 해결. 예약 화면은 자체 queryset(`reservations/views.py:21`) |

## 4. 영향 범위

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `views.py:product_list` | 판매 중 상품만 보임(R1), 순서(R2), 상품명 링크(R6), 변경 즉시 반영(R7) | `product_list.html:18-21` |
| `views.py:product_list` | 종류 선택으로 걸러 보기(새 기능) | `views.py:31-34` |
| `views.py:product_list` | 제목 옆 상품 수 「N개」(새 기능) | `product_list.html:5` |
| `views.py:product_list` | 골드 회원가 칸(새 기능) | `product_list.html:22` |
| `models.py:ingredient_names` | 목록의 주요 재료(R3) | `product_list.html:23` |
| `models.py:stock_total` | 목록의 재고 · 품절(R4, R7) | `product_list.html:24-25` |
| `models.py:rating_summary` | 목록의 별점(R5, R7) | `product_list.html:27` |
| `models.py:rating_summary` | 상품 상세의 리뷰 머리 별점(새 기능) | `product_detail.html:21` |

- 함께 영향받는 화면: 상품 상세(별점). 상세의 재료와 재고는 `shop_views.py:24-25`에서 따로 읽으므로 영향이 없다.
- 영향 없음: 홈(`category_nav`는 바꾸지 않는다), 장바구니, 주문, 픽업 예약(세 속성을 쓰지 않는다. 검색 결과 사용처는 위 두 템플릿뿐).

## 5. 테스트로 지킬 후보

- R1 ~ R7
- 상품 상세의 별점 (R5와 같은 데이터로: 4, 4, 5, 4 + 숨김 1 → 「4.3 (4)」, 보이는 리뷰 없음 → 「리뷰 없음」)
- 종류 선택, 상품 수 표시, 골드 회원가 칸

`notes/keep-1.md`에는 지금 R4(품절) 한 줄만 있다.
