"""Reconcile one controlled M3 synthetic vaccination submission's logged UUIDs.

Compare per-record sent and acknowledged events with durable SQL receipts and
their canonical dose references. This checks ONE small run; not full Annex C
global phantom detection, broker lag, E1-E6, or 20-run durability evidence.
"""
from __future__ import annotations
import argparse
import json
import os
import sys
import uuid
from pathlib import Path
import psycopg

DEFAULT_DB = "postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable"

def events(path: Path) -> list[dict]:
    rows=[]
    with path.open(encoding="utf-8") as handle:
        for n,line in enumerate(handle,1):
            if not line.strip():
                raise ValueError(f"Empty event at {path}:{n}")
            item=json.loads(line)
            if not isinstance(item,dict) or "record_id" not in item:
                raise ValueError(f"Missing record ID at {path}:{n}")
            item["record_id"]=str(uuid.UUID(item["record_id"]))
            rows.append(item)
    return rows

def main() -> int:
    parser=argparse.ArgumentParser(description="Match local UUID sent/ACK logs to CockroachDB receipts")
    parser.add_argument("--run",required=True,type=Path,help="Existing evidence/raw/m3-submission-* directory")
    args=parser.parse_args()
    try:
        sent=events(args.run/"sent.jsonl")
        ack=events(args.run/"ack.jsonl")
        sent_ids={e["record_id"] for e in sent}
        ack_ids={e["record_id"] for e in ack}
        bad_ack=ack_ids-sent_ids
        print(f"Sent attempt events: {len(sent)}; unique UUIDs: {len(sent_ids)}")
        print(f"ACK events: {len(ack)}; unique UUIDs: {len(ack_ids)}")
        if not ack_ids:
            raise ValueError("ACK log contains no UUIDs")
        if bad_ack:
            print(f"FAIL: ACK UUIDs absent from sent log: {len(bad_ack)}")
            return 1
        if len(ack)!=len(ack_ids):
            print("FAIL: repeated ACK events for one UUID in run")
            return 1
        for e in ack:
            if e.get("ack_stage")!="rabbitmq_quorum_publisher_confirm":
                raise ValueError("ACK log contains unexpected acknowledgement stage")
        # Query only the run-specific IDs; never compare against all historical
        # vaccinations because previous smoke tests share the same database.
        with psycopg.connect(os.getenv("NIDH_DB_URL",DEFAULT_DB),connect_timeout=10) as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """SELECT r.record_id,r.outcome,r.dose_id,
                              v.first_record_id,v.child_id,v.vaccine_code,v.dose_no
                         FROM nidh_m3.public.submission_receipts AS r
                         LEFT JOIN nidh_m3.public.vaccinations AS v ON v.dose_id=r.dose_id
                        WHERE r.record_id = ANY(%s)""",
                    ([uuid.UUID(x) for x in ack_ids],),
                )
                rows=cursor.fetchall()
        seen={str(r[0]):r for r in rows}
        missing=ack_ids-set(seen)
        unlinked={rid for rid,r in seen.items() if r[2] is None or r[3] is None}
        invalid={rid for rid,r in seen.items() if r[1] not in ("accepted","duplicate")}
        # Scope-only logical duplicates: same dose may have multiple distinct
        # UUID receipts pointing at one canonical row, which is allowed.
        logical: dict[tuple[str,str,int],set[str]]={}
        for row in seen.values():
            if row[3] is not None:
                logical.setdefault((row[4],row[5],row[6]),set()).add(str(row[2]))
        dup_keys={k:v for k,v in logical.items() if len(v)>1}
        outcomes={}
        for row in seen.values():
            outcomes[row[1]]=outcomes.get(row[1],0)+1
        print(f"Database receipts for ACK IDs: {len(seen)}")
        print(f"Receipt outcomes: {outcomes}")
        print(f"Missing ACK IDs in DB: {len(missing)}")
        print(f"Missing canonical dose links: {len(unlinked)}")
        print(f"Unexpected receipt outcomes: {len(invalid)}")
        print(f"Logical dose keys with >1 canonical dose: {len(dup_keys)}")
        if missing or unlinked or invalid or dup_keys:
            print("FAIL: this run has not fully reconciled; check worker logs and queue lag")
            if missing:
                print("Example missing IDs:",", ".join(sorted(missing)[:3]))
            return 1
        print("PASS: every ACKed UUID has a durable accepted/duplicate receipt linked to a canonical dose")
        print("LIMIT: run-scoped receipt check only; full Annex C needs queue drain, global sent/ACK reconciliation and fault trials")
        return 0
    except (OSError,ValueError,psycopg.Error,json.JSONDecodeError) as exc:
        print(f"FAIL: {type(exc).__name__}: {exc}",file=sys.stderr)
        return 1

if __name__=="__main__":
    sys.exit(main())
