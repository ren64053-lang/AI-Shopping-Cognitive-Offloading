"""Create/optionally send bounded single-turn Decisions API requests. No network without --send."""
import os, argparse, json, csv, time, hashlib, urllib.request, urllib.error
from pathlib import Path
from prepare import savecsv, ROOT, digest
MODEL='gemini-decision-2'
URL='https://generativelanguage.googleapis.com/v1beta/decisions'
TAGS='EMFIRT'
def request_payload(item,q):
    return {'model':MODEL,'input':item['input'],'questions':q}
def decode(raw):
    out={}
    for k in TAGS:
        a=raw['answers'][k]
        p=a['probabilities']
        if a['type']!='choice' or set(p)!={'yes','no','unclear'} or a['choice'] not in p:
            raise ValueError('unexpected choice data')
        if any(not 0<=float(n)<=1 for n in p.values()) or abs(sum(p.values())-1)>0.03:
            raise ValueError('invalid class probabilities')
        out[k]={'code':{'yes':'1','no':'0','unclear':'U'}[a['choice']],
                'p_yes':p['yes'],'p_no':p['no'],'p_unclear':p['unclear'],'confidence':a['confidence']}
    return out
def query(data,key):
    req=urllib.request.Request(URL,data=json.dumps(data).encode('utf-8'),headers={'x-goog-api-key':key,'Content-Type':'application/json'},method='POST')
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req,timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as ex:
            if ex.code not in (429,500,502,503,504) or attempt==3:raise
            time.sleep(2**(attempt+1))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('work',type=Path)
    p.add_argument('split',choices=['dev','test','main','early'])
    p.add_argument('--send',action='store_true',help='Upload text to Google and potentially incur charges.')
    p.add_argument('--limit',type=int,default=1,help='Maximum number of new turns (initial request plus up to three retries each).')
    a=p.parse_args()
    if a.limit<1:raise SystemExit('Use a positive turn limit.')
    qs=json.loads((ROOT.parent/'提示词'/'questions.json').read_text(encoding='utf-8'))
    assert set(qs)==set(TAGS)
    key=os.environ.get('GEMINI_API_KEY')
    if a.send and not key: raise SystemExit('GEMINI_API_KEY is not set.')
    records=[json.loads(l) for l in (a.work/'inputs.jsonl').open(encoding='utf-8')]
    records=[r for r in records if r['split']==a.split]
    fingerprint=digest([MODEL,qs])
    print('split',a.split,'turns',len(records),'questions SHA256',fingerprint)
    if not a.send:
        example=request_payload(records[0],qs)
        print('DRY RUN. No upload. Example local request:',json.dumps(example,ensure_ascii=False,indent=2))
        return
    loc=a.work/('api_'+fingerprint[:12]);loc.mkdir(exist_ok=True)
    out=[];calls=0
    for r in records:
        tid=r['turn_id']; dest=loc/(tid+'.json');data=request_payload(r,qs)
        if dest.exists():
            event=json.loads(dest.read_text(encoding='utf-8'))
            if event['payload_sha256']!=digest(data):raise SystemExit('Cached input mismatch '+tid)
        elif calls<a.limit:
            calls+=1
            try:
                raw=query(data,key); decode(raw)
            except urllib.error.HTTPError as ex:
                raise SystemExit('HTTP %s at %s. Review this record and quota before resuming. No negative label assigned.'%(ex.code,tid))
            event=dict(model=MODEL,when_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),turn_id=tid,
                       questions_sha256=fingerprint,payload_sha256=digest(data),response=raw)
            tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(event,ensure_ascii=False),encoding='utf-8');tmp.replace(dest)
        else:continue
        result=decode(event['response'])
        row={'turn_id':tid}
        for k in TAGS:row[k]=result[k]['code']
        row['review_reason']=''
        for k in TAGS:
            for item,val in result[k].items():
                if item!='code':row[k+'_'+item]=val
        out.append(row)
    if out:
        savecsv(loc/(a.split+'_raw.csv'),out)
        print('Model output, not adjudicated:',loc,'completed',len(out),'of',len(records))
if __name__=='__main__':main()
