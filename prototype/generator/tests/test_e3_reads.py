"""Offline E3 driver checks; never reach local services or emit records."""
from generator.e3_reads import classify, USERS, SUMMARY_USERS, DURATION


def test_e3_fixed_user_mix():
    assert USERS == 200
    assert SUMMARY_USERS == 140
    assert USERS - SUMMARY_USERS == 60
    assert DURATION == 600


def test_e3_status_classification():
    assert classify(200) == "ok"
    assert classify(401) == "auth_error"
    assert classify(403) == "auth_error"
    assert classify(429) == "rate_limited"
    assert classify(503) == "server_error"
    assert classify(422) == "other_http_error"
