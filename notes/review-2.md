**1. 결론:** 필수 수정은 없습니다. 다만 저는 읽기 전용이라 `check.py 2 --label after`를 실행하지 않았습니다. 이 명령은 `harness/results/2/measure-after.json`을 덮어쓰기 때문입니다. 대신 파일을 저장하지 않는 `check.py 2`를 한 번 실행했고, 범위는 git으로 확인했습니다.

아래 경로는 모두 `C:\Users\82104\Downloads\lab\module\app\` 기준입니다.

**2. 확인 결과**

| 확인 | 결과 | 근거 (파일:줄 또는 명령 출력) |
|---|---|---|
| 약속한 범위: 앱 파일 | 통과 (git으로 직접 확인) | `git diff baseline-2`와 `git status`의 바뀐 파일은 `catalog/context_processors.py`, `catalog/shop_views.py`, `catalog/templatetags/member.py`, `templates/partials/header_extra.html`, 새 파일 `catalog/pricing.py`입니다. 「수정 파일」 5개와 일치합니다 |
| 약속한 범위: 테스트 · 검증 도구 · 검증 기준 | 그대로 | 위 git 출력에 `catalog/tests/`, `reservations/tests/`, `harness/` 변경이 없습니다. `[범위]` 줄은 만들지 않았습니다 |
| 회귀 | 통과 | `[회귀 테스트] 7개 중 7개 통과` |
| 재현 | 통과 | `[재현 테스트] 3개 중 3개 통과` |
| 그 밖의 테스트 | 통과 | `[그 밖의 테스트] test_2_ids.py — 4개 중 4개 통과` |
| 영향 범위 | 테스트 없는 기능 없음 | `[영향 범위] 바꿀 코드 9곳 → 영향을 받는 기능 10개 · 그중 테스트가 없는 기능 0개` |
| 업무 규칙 P1~P4 | 어긴 줄 없음 | `catalog/pricing.py:13-16`에서 일반 등급은 정가 그대로, 나머지는 정수 계산 후 10원 미만을 버립니다. 상세(`shop_views.py:17`), 장바구니(`:63`), 주문(`:82`), 목록(`member.py:17`)이 같은 함수를 씁니다 |
| 제약 1~4 | 어긴 줄 없음 | 설정 읽기는 `pricing.py:8` 한 곳입니다. 화면 코드에 할인 숫자와 버림 규칙이 없습니다. `bakery/settings.py`는 그대로(`gold: 10`)이고, 표시 형식과 화면 구성도 그대로입니다 |
| 완료 조건 1: 모든 화면이 P1~P4대로 | 충족 | 위 회귀 · 재현 테스트 결과(C1 포함) |
| 완료 조건 2: 설정 한 곳으로 다섯 화면 | 충족 | G1(15% 덮어쓰기) 통과, G2 통과 |
| 테스트 값에 맞춘 분기 · 상수 | 없음 | `pricing.py`와 바뀐 줄을 모두 읽었습니다 |

측정값은 제가 잰 것이 아니라 이미 있던 `harness/results/2/measure-after.json`을 읽은 것입니다. 생성 시각(17:03:02)은 앱 파일의 마지막 수정(17:01:57)보다 뒤입니다. before에서 after로 다음과 같이 바뀌었습니다.

| 항목 | before | after |
|---|---|---|
| 장바구니 단가 | 3,920 | 3,910 |
| 설정 반영 화면 | 2/5 | 5/5 |
| 설정 참조 | 2 | 1 |
| 하드코딩 | 3 | 0 |
| 15%로 바꿀 곳 | 4 | 1 |

**3. 지적**

| 구분 | 파일:줄 | 무엇이 문제인가 | 고칠 방법 |
|---|---|---|---|
| 참고 | `notes/FEATURE_MAP.md` (F-PRICING-001~007 행 등) | 새 파일 `catalog/pricing.py`가 매핑에 없습니다. `CLAUDE.md`의 「매핑 유지 규칙」상 적어야 합니다. 지금은 매핑에 없으면 전부 돌리므로 검사가 빠지지는 않습니다 | 메인 대화가 관련 기능 행의 코드 칸에 `catalog/pricing.py`를 더합니다. context processor를 통해 모든 화면이 실행하므로 「(공용)」을 붙입니다 |

필수 수정은 없습니다.

**4. 확인하지 못한 것**
- `check.py 2 --label after`를 제가 실행하지 않았습니다. 따라서 `[범위]` 줄과 before/after 비교 출력은 없습니다. 보고에 그 줄이 필요하면 `.\.venv\Scripts\python.exe harness\check.py 2 --label after`를 실행해야 합니다.
- `check.py all`은 이 리뷰 범위가 아니어서 실행하지 않았습니다. 문제 1 · 3이 깨지지 않았는지는 확인하지 않았습니다.
- 브라우저로 화면을 직접 열어 보지는 않았습니다.

---

## 두 번째 리뷰 (requesting-code-review, `baseline-2` → `fixed-2`)

**결론:** 필수 수정은 없습니다. 병합해도 됩니다(Ready to merge: Yes). 참고 지적은 1건입니다.

### 잘한 점
- 네 곳에 따로 있던 계산과 할인율 참조를 `catalog/pricing.py` 한 곳으로 모았습니다. 장바구니의 반올림 원인이 사라졌고, 상세·목록·장바구니·주문이 같은 함수를 씁니다. 일반 등급은 버림 없이 정가를 돌려줘 P1을 지킵니다.
- 배너의 할인율을 설정에서 읽습니다. 검색한 범위에서 앱 코드의 설정 참조는 `pricing.py:8` 한 곳뿐이고, 화면 코드에 할인 숫자가 남아 있지 않습니다.
- 앱 코드 변경은 승인된 「수정 파일」 5개뿐입니다. 테스트, `harness/`, `bakery/settings.py`(제약 3)는 이 범위에서 바뀌지 않았습니다. 화면 템플릿은 배너의 숫자만 바뀌어 표시 형식과 구성이 그대로입니다(제약 4).
- `check.py 2`(`--label` 없음) 출력:
  - `[회귀 테스트] 7개 중 7개 통과`
  - `[재현 테스트] 3개 중 3개 통과`
  - `[그 밖의 테스트] test_2_ids.py … 4개 중 4개 통과`
  - 지금 작업 트리에서 돌렸습니다. `catalog/` · `templates/` · `bakery/` · `harness/`는 fixed-2와 차이가 없음을 `git diff`로 확인했습니다.

### 필수 수정 (Critical · Important)
없음

### 참고 (Minor)

| 파일:줄 | 문제 | 왜 중요한가 | 고칠 방법 | 확인 |
|---|---|---|---|---|
| `notes/FEATURE_MAP.md:25` (F-PRICING-004) | 코드 칸에 `catalog/pricing.py:discount_rate`만 있고 `member_price`가 없습니다. P4 테스트는 상세 회원가 3,910원까지 확인하므로 `member_price`도 실행합니다(`test_2_features.py`의 `BannerTest`). | 매핑을 함수 단위로 읽으면 `member_price`를 고쳤을 때 이 테스트가 선별에서 빠집니다. 지금은 `pricing.py`가 「공용」이라 전부 돌리게 되어 실제 누락은 없습니다. | 그 행에 `catalog/pricing.py:member_price` (공용)을 더합니다. | 직접 확인 |

### 판단하지 않고 남긴 것 (Declined to judge)
- 수정 전에 저장된 주문의 금액: 저장된 값을 그대로 보여 주는 것은 명세 범위 밖이고, 분석에도 그렇게 적혀 있습니다.
- `order_create`가 트랜잭션 없이 주문과 주문 줄을 저장합니다: 이번 변경 전부터 있던 코드입니다.
- 장바구니에 담은 뒤 판매 중지된 상품도 주문됩니다(`in_bulk`에 `is_active` 조건이 없음): 이번 변경 전부터 있던 코드입니다.
- 할인율이 0%일 때 배너가 「0% 할인」으로 보입니다: P4(적는 값 = 적용 값)에는 맞고, 0% 운영은 명세에 없습니다.
- 소수 할인율(예: 12.5)의 부동소수점 계산: 명세와 설정은 정수 %만 씁니다.
- `context_processors.py`의 `discount_rate("gold")`는 설정에 `gold` 키가 없으면 모든 화면이 오류가 납니다: 등급은 일반·골드 둘로 정해져 있습니다.
- 「문제 기록」 절의 옛 줄 번호(`shop_views.py:70` 등): 수정 전 분석 기록이라 위반이 아닙니다.

### 확인하지 못한 것
- `--label` 검사와 `measure.py`는 지시대로 돌리지 않았습니다. 그래서 before/after 수치와 `[범위]` 줄은 확인하지 않았고, 범위는 `git diff --stat`으로만 봤습니다.
- `check.py all`, 뮤테이션, 브라우저 화면 확인은 하지 않았습니다.
- `notes/review-*.md`는 읽지 않았습니다.
