"""Reproducible Public-v1 2/4 -> restart -> resume -> 4/4 regression."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen


GOAL = ("Using Wikipedia only, determine which of Mercury, Venus, Earth, and Mars has the longest sidereal rotation period. "
        "Visit and compare the relevant planet articles. Do not confuse rotation period with orbital period or solar day. "
        "Return the planet, the rotation period, and the Wikipedia article URLs used.")


def call(base, method, path, body=None, headers=None):
    request=Request(base+path,data=None if body is None else json.dumps(body).encode(),method=method,
        headers={"Content-Type":"application/json",**(headers or {})})
    with urlopen(request,timeout=300) as response: return json.loads(response.read())


def main():
    parser=argparse.ArgumentParser(); parser.add_argument("mode",choices=["start","resume"]); parser.add_argument("--base",default="http://127.0.0.1:8899")
    parser.add_argument("--output",default="results/browser_perception_navigation_v01/resume"); args=parser.parse_args(); out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    request={"goal":GOAL,"execution_mode":"MANAGED","semantic_policy":"AUTO","context":{"start_url":"https://en.wikipedia.org/wiki/Solar_System",
        "allowed_hosts":["en.wikipedia.org"],"headed":True,"model":"gemma-native"},"capabilities":["browser.navigate","browser.read_page","browser.click","browser.search"],
        "policy":{"max_model_calls":16,"max_steps":20}}
    if args.mode=="start":
        request["policy"]["max_evidence_items"]=2; run=call(args.base,"POST","/v1/runs",request)
        frontier=call(args.base,"GET",f"/v1/runs/{run['run_id']}/frontier"); evidence=call(args.base,"GET",f"/v1/runs/{run['run_id']}/evidence")
        payload={"request":request,"run":run,"frontier":frontier,"evidence":evidence}; (out/"partial.json").write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
        print(json.dumps({"run_id":run["run_id"],"status":run["status"],"satisfied":frontier["satisfied"],"required":frontier["required"]}))
    else:
        partial=json.loads((out/"partial.json").read_text(encoding="utf-8")); run_id=partial["run"]["run_id"]
        run=call(args.base,"POST",f"/v1/runs/{run_id}/resume",request,{"Idempotency-Key":"browser-hardening-resume-1"})
        repeated=call(args.base,"POST",f"/v1/runs/{run_id}/resume",request,{"Idempotency-Key":"browser-hardening-resume-1"})
        frontier=call(args.base,"GET",f"/v1/runs/{run_id}/frontier"); evidence=call(args.base,"GET",f"/v1/runs/{run_id}/evidence")
        payload={"request":request,"run":run,"idempotent_repeat_status":repeated["status"],"frontier":frontier,"evidence":evidence}
        (out/"completed.json").write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
        print(json.dumps({"run_id":run_id,"status":run["status"],"repeat":repeated["status"],"satisfied":frontier["satisfied"],"required":frontier["required"]}))


if __name__=="__main__": main()
