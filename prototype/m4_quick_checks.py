"""Small safe Milestone 4 local demonstrations; not substitutes for scored E1–E6.

Only synthetic localhost APIs, bounded traffic, and read-only CockroachDB queries.
"""
from __future__ import annotations
import argparse
import asyncio
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psycopg

API = 'http://127.0.0.1:8000'
DB = os.getenv('NIDH_DB_URL', 'postgresql://root@127.0.0.1:26259/nidh_m3?sslmode=disable')


def db_check():
    print('E6-style database consistency check (read-only; entire current synthetic database)')
    statements = {
        'canonical_vaccinations': 'SELECT count(*) FROM nidh_m3.public.vaccinations',
        'accepted_receipts': "SELECT count(*) FROM nidh_m3.public.submission_receipts WHERE outcome='accepted'",
        'duplicate_receipts': "SELECT count(*) FROM nidh_m3.public.submission_receipts WHERE outcome='duplicate'",
        'unlinked_receipts': '''SELECT count(*) FROM nidh_m3.public.submission_receipts r
          LEFT JOIN nidh_m3.public.vaccinations v ON v.dose_id=r.dose_id
          WHERE v.dose_id IS NULL''',
        'duplicate_logical_doses': '''SELECT count(*) FROM (
          SELECT child_id,vaccine_code,dose_no FROM nidh_m3.public.vaccinations
          GROUP BY child_id,vaccine_code,dose_no HAVING count(*)>1) AS duplicates''',
        'sensor_readings': 'SELECT count(*) FROM nidh_m3.public.sensor_readings',
        'mock_sms_alerts': 'SELECT count(*) FROM nidh_m3.public.mock_sms_alerts',
    }
    with psycopg.connect(DB, connect_timeout=8, autocommit=True) as con:
        with con.cursor() as cur:
            for title, sql in statements.items():
                cur.execute(sql)
                value = cur.fetchone()[0]
                print(f'{title}: {value}')
                if title in ('unlinked_receipts','duplicate_logical_doses') and value != 0:
                    print(f'CHECK: {title} is nonzero')
    print('NOTE: Aggregate consistency check, NOT run-scoped ACK reconciliation or proof of zero loss.')


def payload(index:int):
    now=datetime.now(timezone.utc).isoformat()
    return {'record_id':str(uuid.uuid4()), 'child_id':f'SYN-{(9000000000+index):010d}',
            'facility_id':'F0001','district_id':'D001','vaccine_code':'BCG','dose_no':1,
            'batch_no':'SYN-M4-QUICK','device_id':'SYN-M4-QUICK-DEVICE',
            'administered_at':now,'device_ts':now,'synthetic':True}


async def burst():
    """12 synthetic submissions, bounded 2-concurrency local burst."""
    print('E2-style MICRO-burst: 12 synthetic records, max 2 simultaneous requests')
    print('This is NOT the prescribed 30-minute E2 campaign or a saturation test.')
    sem=asyncio.Semaphore(2)
    unique_start=uuid.uuid4().int % 700000000
    records=[payload(unique_start+i) for i in range(12)]
    async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
        async def submit(r):
            async with sem:
                begin=time.perf_counter()
                response=await client.post(API+'/v1/vaccinations/batch',json={'records':[r]})
                body=response.json() if response.status_code==200 else {}
                good=(response.status_code==200 and body.get('confirmed_records')==1 and
                      body.get('ack_stage')=='rabbitmq_quorum_publisher_confirm')
                return (good,round((time.perf_counter()-begin)*1000,1),response.status_code)
        results=await asyncio.gather(*(submit(r) for r in records),return_exceptions=True)
    ok=sum(isinstance(r,tuple) and r[0] for r in results)
    print(f'Publisher-confirmed vaccination records: {ok}/12')
    print('HTTP latency (ms):', [r[1] for r in results if isinstance(r,tuple)])
    print('ACK is not proof of database persistence; worker will process asynchronously.')
    if ok!=12: raise RuntimeError('Some messages were not confirmed; do not claim PASS')
    print('PASS: bounded E2-style ingestion micro-burst completed')


def e3_read():
    """Authenticated Read API request, token loaded server-side from local env."""
    env=Path('evidence/raw/m3-runtime/rbac-demo.env')
    if not env.is_file():
        print('SKIPPED: saved demonstration token env is absent. No RBAC secrets printed.')
        return
    vals=dict(line.strip().split('=',1) for line in env.read_text().splitlines() if '=' in line)
    token=vals.get('NIDH_ANALYST_TOKEN')
    if not token:
        print('SKIPPED: analyst token not configured.')
        return
    print('E3-style read micro-check: three sequential requests, not 200 concurrent users')
    with httpx.Client(timeout=15,trust_env=False) as client:
        for i in range(3):
            t=time.perf_counter()
            response=client.get('http://127.0.0.1:8001/v1/reads/districts/D001',headers={'X-NIDH-Token':token})
            latency=(time.perf_counter()-t)*1000
            if response.status_code!=200:
                print(f'CHECK: Read API returned HTTP {response.status_code}; start the existing 8001 service')
                return
            result=response.json()
            print(f'Request {i+1}: HTTP {response.status_code}; {latency:.1f} ms; '
                  f'cache={result.get("cache")}; count={result.get("total_vaccinations")}')
    print('PASS: authenticated read requests completed; not the scored E3 concurrency experiment')


def evidence():
    p=Path('evidence/raw')
    names=['m4-e1-','m4-e2-','m4-e3-','m4-e4-','m4-e5-','m4-e6','m4-annex-c-d1']
    print('Recorded Milestone 4 evidence folders (read-only):')
    found=0
    for x in sorted(p.iterdir()) if p.exists() else []:
        if x.is_dir() and any(x.name.startswith(z) for z in names):
            found+=1
            print(' •', x)
            for file in ['summary.json','reconciliation.json','summary.jsonl']:
                if (x/file).exists(): print('    ',file)
    print(f'Total local evidence folders: {found}')
    print('These are previous test artifacts; listing them does not rerun or revalidate them.')


def reconcile():
    """Use the repo's own E1 reconciliation, scoped to saved evidence, no overwrite."""
    import subprocess
    base=Path('evidence/raw')
    candidates=[x for x in base.glob('m4-e1-*') if x.is_dir() and
                all((x/f).is_file() for f in ('manifest.jsonl','sent.jsonl','ack.jsonl',
                                                'sensor_sent.jsonl','sensor_ack.jsonl'))]
    if not candidates:
        raise RuntimeError('No complete local E1 evidence folders found. Nothing changed.')
    selected=max(candidates,key=lambda x:x.stat().st_mtime)
    output=selected/('reconciliation-dashboard-'+uuid.uuid4().hex[:8]+'.json')
    print('Reconcile latest local E1 run:',selected,flush=True)
    print('Using saved ACKs, broker queue snapshot and CockroachDB receipts.',flush=True)
    print('Will refuse the run if queues have not drained.',flush=True)
    result=subprocess.run([sys.executable,'prototype/integration/reconcile_e1.py',
                           '--run',str(selected),'--out',str(output)],
                          capture_output=True,text=True,timeout=95)
    print((result.stdout+'\n'+result.stderr)[-9000:])
    if result.returncode!=0: raise RuntimeError('Reconciliation did not pass; inspect output and queue status')
    print('PASS: E1 run-scoped reconciliation (not global phantom=0)')

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('check',choices=['consistency','burst','read','evidence','reconcile'])
    args=parser.parse_args()
    if args.check=='consistency': db_check()
    elif args.check=='burst': asyncio.run(burst())
    elif args.check=='read': e3_read()
    elif args.check=='reconcile': reconcile()
    else: evidence()

if __name__=='__main__':main()
