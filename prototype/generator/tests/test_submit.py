"""Offline sender tests. No real network, broker or database access."""
from __future__ import annotations

import json
import random
from datetime import datetime, timezone

import httpx
import pytest

from generator.generate import vaccination
from generator.submit import (
    append_events, confirmed_response, load_records, secure_local_endpoint,
    submit_records,
)


def items(count=2):
    rng = random.Random(7)
    now = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
    return [vaccination(i, rng, now) for i in range(count)]


def ack_response(request, record_ids=None, stage="rabbitmq_quorum_publisher_confirm"):
    payload = json.loads(request.content)
    ids = [r["record_id"] for r in payload["records"]]
    return httpx.Response(200, json={
        "status": "acknowledged",
        "record_ids": ids if record_ids is None else record_ids,
        "confirmed_records": len(ids),
        "ack_stage": stage,
    })


def test_local_url_accepted():
    assert secure_local_endpoint("http://127.0.0.1:8000") == "http://127.0.0.1:8000/v1/vaccinations/batch"


@pytest.mark.parametrize("url", [
    "https://127.0.0.1:8000", "http://example.com:8000",
    "http://127.0.0.1:8000/unexpected", "http://localhost:8000?leak=yes",
    "http://127.0.0.1", "http://127.0.0.1:99999",
])
def test_remote_or_ambiguous_api_rejected(url):
    with pytest.raises(ValueError):
        secure_local_endpoint(url)


def test_existing_file_validated_before_submit(tmp_path):
    path = tmp_path / "source.jsonl"
    data = items()
    path.write_text("".join(json.dumps(x) + "\n" for x in data))
    assert load_records(path) == data
    path.write_text(json.dumps(data[0]) + "\n" + json.dumps(data[0]) + "\n")
    with pytest.raises(ValueError, match="Duplicate UUID"):
        load_records(path)


def test_confirmed_response_requires_all_uuids():
    data = items()
    request = httpx.Request("POST", "http://127.0.0.1:8000", json={"records": data})
    assert confirmed_response(ack_response(request), data)
    assert not confirmed_response(
        ack_response(request, record_ids=[data[0]["record_id"], data[0]["record_id"]]), data
    )
    assert not confirmed_response(
        ack_response(request, stage="unknown_stage"), data
    )


def test_sent_and_ack_are_append_only(tmp_path):
    path = tmp_path / "events.jsonl"
    append_events(path, [{"record_id": "SYN-1"}])
    append_events(path, [{"record_id": "SYN-2"}])
    assert len(path.read_text().splitlines()) == 2


def test_successful_batch_writes_both_logs(tmp_path):
    data = items(2)
    client = httpx.Client(transport=httpx.MockTransport(ack_response))
    try:
        count, batches = submit_records(
            data, client, "http://127.0.0.1:8000/v1/vaccinations/batch",
            tmp_path / "run", batch_size=2, sleep=lambda _: None,
        )
    finally:
        client.close()
    assert (count, batches) == (2, 1)
    sent = [json.loads(x) for x in (tmp_path / "run/sent.jsonl").read_text().splitlines()]
    ack = [json.loads(x) for x in (tmp_path / "run/ack.jsonl").read_text().splitlines()]
    assert len(sent) == len(ack) == 2
    assert {e["record_id"] for e in sent} == {e["record_id"] for e in ack}


def test_uncertain_first_attempt_reuses_uuids_and_only_logs_confirmed_ack(tmp_path):
    data = items(2)
    attempts = []
    def handler(request):
        received = json.loads(request.content)
        attempts.append([x["record_id"] for x in received["records"]])
        if len(attempts) == 1:
            return httpx.Response(503, json={"error": "uncertain"})
        return ack_response(request)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        count, batches = submit_records(
            data, client, "http://127.0.0.1:8000/v1/vaccinations/batch",
            tmp_path / "retry", batch_size=2, attempts=2, sleep=lambda _: None,
        )
    finally:
        client.close()
    assert (count, batches) == (2, 1)
    assert attempts[0] == attempts[1]
    assert len((tmp_path / "retry/sent.jsonl").read_text().splitlines()) == 4
    assert len((tmp_path / "retry/ack.jsonl").read_text().splitlines()) == 2


def test_malformed_success_is_never_logged_as_ack(tmp_path):
    data = items(1)
    def handler(request):
        return ack_response(request, record_ids=[])
    client = httpx.Client(transport=httpx.MockTransport(handler))
    try:
        with pytest.raises(RuntimeError, match="mismatched"):
            submit_records(
                data, client, "http://127.0.0.1:8000/v1/vaccinations/batch",
                tmp_path / "mismatch", sleep=lambda _: None
            )
    finally:
        client.close()
    assert len((tmp_path / "mismatch/sent.jsonl").read_text().splitlines()) == 1
    assert not (tmp_path / "mismatch/ack.jsonl").exists()


def test_four_hundred_error_never_acknowledged(tmp_path):
    client = httpx.Client(transport=httpx.MockTransport(lambda _: httpx.Response(422)))
    try:
        with pytest.raises(RuntimeError, match="HTTP 422"):
            submit_records(
                items(1), client, "http://127.0.0.1:8000/v1/vaccinations/batch",
                tmp_path / "invalid", sleep=lambda _: None
            )
    finally:
        client.close()
    assert not (tmp_path / "invalid/ack.jsonl").exists()
