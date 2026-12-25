import pytest

from whobroke.javascript import classify


@pytest.mark.parametrize("code, passed, failed, expected", [
    (0, 1, 0, "pass"),
    (1, 0, 1, "fail"),
    (1, 3, 0, "fail"),   # unhandled error after the tests passed
    (0, 0, 0, "error"),  # no test matched the name
])
def test_classify(code, passed, failed, expected):
    assert classify(code, {"numPassedTests": passed, "numFailedTests": failed}) == expected
