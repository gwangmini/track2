"""회원 등급별 할인율과 회원가 계산. 가격을 보여 주는 화면은 모두 여기를 쓴다."""

from django.conf import settings


def discount_rate(tier):
    """운영 설정에 정한 등급의 할인율(%)."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 일반 등급은 정가 그대로다."""
    if tier == "basic":
        return price
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림
