# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

## 잰 결과 (harness/results/2/measure-repro.json)
- 골드 · 호두 깜빠뉴(정가 4,350원) 2개: 목록 3,910원 · 상세 3,910원 · 장바구니 3,920원 / 7,840원 · 주문 7,820원 · 배너 「골드 회원 10% 할인」
- 15%로 덮어쓰면: 목록 3,690 · 상세 3,690 · 장바구니 3,920 · 주문 3,910 · 배너 10% (따라가는 화면 2/5)
- 설정 참조 2곳, 하드코딩 3곳

## 코드 경로
| 화면 (주소) | 경로 | 계산 |
|---|---|---|
| 목록 `/products/` | `catalog/urls.py:9` → `views.product_list` → `templates/catalog/product_list.html:22` → `catalog/templatetags/member.py:14` | 설정 할인율, 10원 미만 버림 (`member.py:16~18`) |
| 상세 `/products/<slug>/` | `urls.py:10` → `shop_views.product_detail` → `product_detail.html:9` | 설정 할인율, 버림 (`shop_views.py:17~19`) |
| 장바구니 `/cart/` | `urls.py:12` → `shop_views.cart_view` → `cart.html:13~20` | `price * 0.9` 반올림 (`shop_views.py:70`) |
| 주문 `/order/` → `/order/<번호>/` | `urls.py:15~16` → `order_create` → 저장 → `order_complete.html:12~20` | `int(price * 0.9) // 10 * 10` (`shop_views.py:92`) |
| 배너(모든 화면) | `bakery/settings.py:43` context processor → `base.html:57` → `header_extra.html:11` | 「10%」를 직접 적음 |

세션에는 상품과 수량만 저장합니다(`shop_views.py:47~49`). 금액은 화면마다 다시 계산합니다.

## 원인과 두 금액의 계산
- 상세: 4,350 × (100 − 10) // 100 = 3,915 → 3,915 − 5 = **3,910원**
- 장바구니: `Decimal(4350 * 0.9)` = 3915 → `quantize(Decimal("1E1"), ROUND_HALF_UP)` = **3,920원**, × 2 = 7,840원
- 주문: int(3915.0) // 10 * 10 = 3,910원, × 2 = 7,820원
- 두 금액이 모두 코드대로 나오므로 원인은 `shop_views.py:70`의 반올림입니다(P2 위반).
- 같은 조건을 화면용 DB의 판매 중 상품 600개에 계산하면 장바구니가 규칙과 다른 상품이 293개, 주문이 다른 상품이 0개입니다.
- 15%를 따라가지 않는 원인은 따로 있습니다. 장바구니 · 주문의 `0.9`와 배너의 「10%」가 직접 적혀 있습니다.

## 15%로 바꿀 때 지금 고쳐야 하는 곳: 4곳
1. `bakery/settings.py:69` — 설정(운영팀)
2. `catalog/shop_views.py:70` — 장바구니
3. `catalog/shop_views.py:92` — 주문
4. `templates/partials/header_extra.html:11` — 배너

목록(`member.py:16`)과 상세(`shop_views.py:17`)는 설정을 따릅니다. `shop_views.py:69` · `:92`의 주석에 적힌 「10%」는 동작에 영향이 없어 세지 않았습니다. 고친 뒤에는 1곳이 될 것으로 예상합니다(측정 전).

## 고칠 방법 두 가지
| 기준 | A. 계산을 `catalog/pricing.py` 한 곳으로 (추천) | B. 화면마다 제자리에서 고침 |
|---|---|---|
| 규칙 · 제약 | P1~P4, 제약 1 · 2를 맞출 수 있음 | 버림 규칙이 뷰에 남고 설정 참조가 여러 곳 (G2 · 제약 1 · 2 위반) |
| 파일 수 | 5 (새 파일 1) | 4 |
| 틀릴 위험 | 공용 함수가 일반 등급까지 버림하면 P1이 깨짐 | 계산식이 다시 어긋날 수 있음 |
| 한계 | 저장된 과거 주문은 그대로 | 같음 |

- 파일이 더 적은 다른 길은 `templatetags/member.py`에 공용 함수를 두고 뷰와 context processor가 가져다 쓰는 것입니다(4파일). 동작은 가능합니다. 다만 업무 계산이 화면용 템플릿 필터 모듈에 들어가고 뷰가 그 모듈에 기대게 되어 A를 추천합니다.
- A의 주의점: 지금 필터와 상세의 식은 `basic`(0%)에도 버림을 적용합니다. 이 식을 장바구니 · 주문에 그대로 쓰면 10원 단위가 아닌 정가가 깎입니다. 일반 등급은 정가를 그대로 돌려줘야 합니다. seed 가격은 모두 10원 단위라 화면 데이터로는 드러나지 않습니다.

## 사용처 검색 근거
검색어: `MEMBER_DISCOUNT_RATES`, `member_price`, `member_tier`, `unit_price`, `0.9`, `10%`, `Decimal` · `quantize`, `include`, `load` (catalog · reservations · bakery · templates)

| 파일 | 고치나 | 이유 |
|---|---|---|
| `catalog/pricing.py` | 새로 만듦 | 할인율 참조와 계산을 한 곳에 둠 |
| `catalog/shop_views.py` | 고침 | 상세 17~19, 장바구니 68~72, 주문 91~94 |
| `catalog/templatetags/member.py` | 고침 | 16~18의 설정 참조와 계산 |
| `catalog/context_processors.py` | 고침 | 배너에 할인율을 넘김 |
| `templates/partials/header_extra.html` | 고침 | 11의 「10%」 |
| `bakery/settings.py` | 안 고침 | 제약 3 |
| `product_list.html` · `product_detail.html` · `cart.html` · `order_complete.html` | 안 고침 | 받은 값을 표시만 함 |
| `catalog/templatetags/bakery_format.py` | 안 고침 | 표시 형식 (제약 4) |
| `catalog/models.py` | 안 고침 | `:96`의 반올림은 별점, `:128`은 저장 칸 |

## 함께 영향받는 화면과 영향 범위
- 상품 목록 · 상세 · 장바구니 · 주문 완료
- context processor와 머리글은 홈 · 픽업 예약을 포함한 모든 화면이 실행합니다: 배너, 회원 등급 선택, 「장바구니 (N)」
- 이미 저장된 주문 화면은 저장된 금액이라 바뀌지 않습니다.
- 지킬 기능 표에 없는 새 기능: 주문 저장과 장바구니 비우기, 회원 등급 선택, 장바구니 개수
- 고친 뒤 테스트가 갈래마다 확인할 곳: 일반/골드, 목록 · 상세 · 장바구니 · 주문 · 배너, 10원 단위가 아닌 정가의 일반 등급
