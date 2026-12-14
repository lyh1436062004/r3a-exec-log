"""Read-only source acquisition from pinned revisions. No downloaded .py is imported or executed."""
from engine import *
from urllib.parse import urlparse

def acquire(record,download=False):
    name,meta=record
    target=DS/name
    check(target.parent==DS and target.name==name,'Path escape')
    src=urlparse(meta['url'])
    check(src.scheme=='https' and src.hostname in ('raw.githubusercontent.com','huggingface.co'),'Unexpected public host')
    if not target.exists() and download:
        with httpx.Client(timeout=90,follow_redirects=True) as client:
            result=client.get(meta['url'])
            result.raise_for_status()
            contents=result.content
        check(hashlib.sha256(contents).hexdigest()==meta['sha256'],'Wrong download '+name)
        with target.open('xb') as out:out.write(contents)
    check(target.is_file() and target.stat().st_size==meta['bytes'] and filehash(target)==meta['sha256'],'Missing or modified '+name)

def verify_sources(download=False):
    DS.mkdir(exist_ok=True,parents=True)
    manifest=load(OUT/'public_sources.json')
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda kv:acquire(kv,download),manifest.items()))
    print('Pinned public sources OK:',len(manifest))

if __name__=='__main__':verify_sources('--download' in sys.argv)
