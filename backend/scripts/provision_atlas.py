"""Explicit operator tool: provision a free, temporary Atlas development cluster.

The URI and claim link are secrets, written ONLY to ignored local files.
It is not persistent production storage until its owner claims it in Atlas.
"""
import json
from pathlib import Path
import httpx
from dotenv import set_key, dotenv_values

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / 'private-data' / 'atlas-provision.json'


def main():
    if META.exists():
        print('A local provisioning record already exists. No additional cluster created.')
        return
    if dotenv_values(ROOT/'.env').get('MONGODB_URI'):
        print('A MongoDB URI is already configured. No additional cluster created.')
        return
    response = httpx.post('https://cloud.mongodb.com/api/atlas/v2/unauth/ephemeralClusters:create',
        headers={'Accept':'application/vnd.atlas.preview+json'}, json={'clusterName':'MedibotV3'}, timeout=60)
    if response.status_code != 201:
        print('Atlas provisioning did not succeed. HTTP status:',response.status_code)
        return
    result = response.json()
    required=('connectionString','claimUrl','clusterId','status','expiresAt')
    if not all(result.get(k) for k in required):
        print('Atlas returned an unusable response. No configuration changed.')
        return
    META.parent.mkdir(exist_ok=True)
    META.write_text(json.dumps(result,indent=2),encoding='utf-8')
    set_key(str(ROOT/'.env'),'MONGODB_URI',result['connectionString'])
    set_key(str(ROOT/'.env'),'MONGODB_DB','medibot')
    (META.parent/'CLAIM_DATABASE.html').write_text('<!doctype html><meta charset="utf-8"><title>Claim your Medibot database</title><h1>Claim your free Atlas database</h1><p>This temporary development database pauses after 48 hours and is deleted after 7 days unless you claim it. No patient data should be stored before claiming and restricting access.</p><a rel="noreferrer" href="'+result['claimUrl']+'">Claim in your MongoDB account</a><p>Keep this file private. It contains an ownership link.</p>',encoding='utf-8')
    print('Temporary free Atlas development cluster provisioned. Status:',result['status'])
    print('Credentials saved only to ignored backend files. Claim required for permanent use.')


if __name__=='__main__':
    main()
