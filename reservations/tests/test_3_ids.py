"""ID 검사(문제 3): 매핑의 ID 형식 · 중복, 매핑과 테스트 주석의 어긋남. 로직: catalog/tests/ids.py"""

from django.test import SimpleTestCase

from catalog.tests.ids import IdChecks


class IdTest(IdChecks, SimpleTestCase):
    problem = 3
