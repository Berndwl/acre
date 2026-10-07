"""Non-frozen English/Dutch diagnostic; excluded from headline benchmark."""
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))
from scripts.run_capability_discovery_v01 import make_service
from src.acre.developer_platform.reranking import TransformersCrossEncoderReranker

def main():
    rows=json.loads((ROOT/'results/capability_discovery_v01/datasets/registry.json').read_text())
    service=make_service(rows)[2]; model=TransformersCrossEncoderReranker(ROOT/'models/bge-reranker-base',batch_size=32)
    cases=[
      ('en-logistics','Retrieve current shipment status','logistics.get_shipment_0','logistics.benchmark',['READ']),
      ('nl-logistics','Haal de huidige status van de zending op','logistics.get_shipment_0','logistics.benchmark',['READ']),
      ('en-finance','Find the matching invoice','finance.search_invoice_0','finance.benchmark',['READ']),
      ('nl-finance','Zoek de bijpassende factuur','finance.search_invoice_0','finance.benchmark',['READ']),
      ('en-calendar','List calendar events','calendar.list_event_0','calendar.benchmark',['READ']),
      ('nl-calendar','Toon de agenda-afspraken','calendar.list_event_0','calendar.benchmark',['READ']),
      ('en-files','Compare two documents','files.compare_document_0','files.benchmark',['READ']),
      ('nl-files','Vergelijk twee documenten','files.compare_document_0','files.benchmark',['READ']),
    ]
    output=[]
    from src.acre.developer_platform.discovery import capability_text
    for case_id,query,gold,group,operations in cases:
        found=service.discover(query,groups=[group],allowed_operations=operations,top_k=20,strategy='HYBRID')
        candidates=found['candidates']; ranked=model.rerank(query,[{'capability_id':r['capability_id'],'text':capability_text(service.capabilities.get(r['capability_id']))} for r in candidates],8)
        hybrid=[r['capability_id'] for r in candidates[:8]]; reranked=[r['capability_id'] for r in ranked]
        output.append({'id':case_id,'language':case_id[:2],'query':query,'gold_family':gold.rsplit('_',1)[0],
          'hybrid_hit':any(x.rsplit('_',1)[0]==gold.rsplit('_',1)[0] for x in hybrid),
          'rerank_hit':any(x.rsplit('_',1)[0]==gold.rsplit('_',1)[0] for x in reranked),'hybrid':hybrid,'reranked':reranked})
    summary={'frozen_benchmark':False,'cases':len(output),'english_hybrid':sum(x['hybrid_hit'] for x in output if x['language']=='en'),
      'english_rerank':sum(x['rerank_hit'] for x in output if x['language']=='en'),'dutch_hybrid':sum(x['hybrid_hit'] for x in output if x['language']=='nl'),
      'dutch_rerank':sum(x['rerank_hit'] for x in output if x['language']=='nl'),'results':output}
    path=ROOT/'results/capability_reranking_v01/test/multilingual_diagnostic.json'; path.write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8'); print(json.dumps({k:v for k,v in summary.items() if k!='results'},indent=2))
if __name__=='__main__': main()
