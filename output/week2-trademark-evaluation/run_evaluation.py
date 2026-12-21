import argparse, json, time, re, os
from datetime import datetime, timezone
from pathlib import Path
from iconevolver.clients.windows.trademark_setup import saved_key
from iconevolver.clients.windows.provider_setup import TEXT_MODELS
from iconevolver.compatibility import environment
from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.providers.pinecone_trademark import TrademarkIndex
from iconevolver.providers.reasoning import create_chat
from iconevolver.services.trademark_advisor import answer_question, response_text, citation_numbers

root=Path(__file__).parent
cases=json.loads((root/'questions.json').read_text(encoding='utf-8-sig'))
parser=argparse.ArgumentParser()
parser.add_argument('--first-only',action='store_true')
args=parser.parse_args()
path=root/'live-results.json'
records=json.loads(path.read_text(encoding='utf-8')) if path.exists() else []
completed={row['id'] for row in records}
key=CredentialStore().get('google')
pine_key=os.environ.get('PINECONE_API_KEY') or saved_key()
if not key or not pine_key:
    raise SystemExit('Missing Google or Pinecone credential; set it up locally.')
model=environment('ICONEVOLVER_REASONING_MODEL') if environment('ICONEVOLVER_REASONING_PROVIDER','google')=='google' else None
model=model or TEXT_MODELS['google'][0]
config=ReasoningConfig('google',model)
index=TrademarkIndex(pine_key)

print('Provider google; model', model, flush=True)

def save():
    tmp=path.with_suffix('.tmp')
    tmp.write_text(json.dumps(records,ensure_ascii=False,indent=2),encoding='utf-8')
    tmp.replace(path)

class Recorder:
    def __init__(self,chat): self.chat=chat; self.result=None; self.called=False; self.duration=None
    def invoke(self,messages):
        self.called=True; begin=time.monotonic()
        try:
            self.result=self.chat.invoke(messages)
            return self.result
        finally: self.duration=round(time.monotonic()-begin,3)

for case in cases:
    if case['id'] in completed: continue
    begin=time.monotonic()
    r=Recorder(create_chat(config,key,max_tokens=4096,low_latency=True)); row={**case,'thinking_level':'low','output_budget':4096,'timestamp_utc':datetime.now(timezone.utc).isoformat(),'model_requested':model}
    try:
        retrieval_begin=time.monotonic()
        matched=index.retrieve(case['question'])
        row['retrieval_seconds']=round(time.monotonic()-retrieval_begin,3)
        # Reuse exactly the retrieved ranking for the app's real answer service.
        class FrozenIndex:
            def retrieve(self,question): return matched
        row['hits']=[{k:m.get(k) for k in ('_id','_score','source_url','retrieved_at','chunk_text')} for m in matched]
        expected=set(case['expected_sources'])
        found={m.get('source_url','').rsplit('/',1)[-1] for m in matched}
        row['hit_at_5']=bool(expected & found) if expected else None
        row['all_expected_sources_retrieved']=expected<=found if expected else None
        answer,passages=answer_question(case['question'],FrozenIndex(),r)
        row['answer']=answer
        row['status']='answered' if not answer.startswith('The generated answer lacked') else 'citation_validation_failed'
        row['citations']=sorted(citation_numbers(answer))
        row['valid_citations']=bool(row['citations']) and max(row['citations'])<=len(passages) and min(row['citations'])>=1
    except Exception as exc:
        row['status']='error'
        row['error_type']=type(exc).__name__
    row['model_called']=r.called
    row['generation_seconds']=r.duration
    row['elapsed_seconds']=round(time.monotonic()-begin,3)
    if r.result is not None:
        row['raw_model_text']=response_text(r.result.content)
        row['usage_metadata']=dict(getattr(r.result,'usage_metadata',None) or {})
        metadata=getattr(r.result,'response_metadata',{}) or {}
        row['model_reported']=metadata.get('model_name') or metadata.get('model') or metadata.get('model_version')
        row['finish_reason']=metadata.get('finish_reason')
    records.append(row); save()
    print(case['id'],row['status'],'seconds',row['elapsed_seconds'],'hit@5',row.get('hit_at_5'), 'model_called',r.called,flush=True)
    if args.first_only: break



