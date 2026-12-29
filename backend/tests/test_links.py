import httpx
import pytest

from scrapers.link_verifier import is_closed


@pytest.mark.parametrize("answer, closed", [
    (httpx.Response(200, text="Apply now"), False),
    (httpx.Response(404), True),
    (httpx.Response(200, text="This position has been filled."), True),
    (httpx.Response(403), None),
    (httpx.Response(503), None),
])
def test_only_a_clear_answer_closes_a_job(answer, closed):
    http = httpx.Client(transport=httpx.MockTransport(lambda request: answer))
    assert is_closed("https://acme.example/jobs/1", http) is closed


def test_a_timeout_does_not_close_a_job():
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    assert is_closed("https://acme.example/1", httpx.Client(transport=httpx.MockTransport(slow))) is None
