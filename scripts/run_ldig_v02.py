"""Execute ACRE-LDIG v0.2 phases in preregistered order."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0,str(ROOT))

from src.acre.discovery_lab.ldig_artifacts import write_ldig_run
from src.acre.discovery_lab.ldig_experiments import finalize_discovery_teacher, finalize_rl_teacher, information_dataset_manifest, latent_dataset_manifest, rl_dataset_manifest, run_discovery_information_ablation, run_discovery_world_model_trust, run_information_gain_v2, run_latent_discovery_v2, run_rl_reachability_pilot, run_rl_teacher_condition, run_transfer_v2, run_world_model_economics_v2


def main() -> None:
    parser=argparse.ArgumentParser(); parser.add_argument("--phase",choices=["latent-discovery","information-gain","rl-pilot","rl-condition","rl-finalize","world-model","discovery-information","discovery-world-model","discovery-teacher-finalize","transfer","cs2"],default="latent-discovery"); parser.add_argument("--seeds",nargs="+",type=int); parser.add_argument("--condition",choices=["R0_STANDARD_RL","R1_RANDOM_CURRICULUM","R2_LLM_TEACHER","R3_ACRE_TEACHER","R4_LLM_PLUS_ACRE","F3_CLUSTER_TEACHER_WITHOUT_ACRE","F4_DISCOVERY_PLUS_ACRE_TEACHER"]); args=parser.parse_args()
    if args.phase=="latent-discovery":
        seeds=args.seeds or [101,103,107,109,113]; result=run_latent_discovery_v2(seeds); representation={"families":["R0_RAW","R1_STANDARDIZED_PCA","R2_LEARNED_AUTOENCODER"],"per_seed":result.pop("representation_manifest")}; dataset=latent_dataset_manifest(seeds[0]); track="latent_discovery"; config={"seeds":seeds,"environment_version":"ldig-hard-latent-v2","clustering_config":{"methods":["K_MEANS","AGGLOMERATIVE","HDBSCAN","GAUSSIAN_MIXTURE"]}}
    elif args.phase=="information-gain":
        seeds=args.seeds or list(range(201,301)); result=run_information_gain_v2(seeds); representation={"version":"anti-greedy-symbolic-evidence-v2","representation_hash":hashlib.sha256(b"anti-greedy-symbolic-evidence-v2").hexdigest()}; dataset=information_dataset_manifest(seeds); track="information_gain"; config={"seeds":seeds,"environment_version":"anti-greedy-v2"}
    elif args.phase=="rl-pilot":
        seeds=args.seeds or [701,709,719,727,733]; result=run_rl_reachability_pilot(seeds); prereg=result["preregistration"]; prereg_path=ROOT/"results"/"ldig_v02"/"rl_teacher"/"rl_target_preregistration.json"; prereg_path.parent.mkdir(parents=True,exist_ok=True); prereg_path.write_text(json.dumps(prereg,indent=2,sort_keys=True),encoding="utf-8"); representation={"policy":"MlpPolicy","algorithm":"PPO","version":"sb3-ppo-cartpole-v2"}; dataset=rl_dataset_manifest(seeds,"reachability-pilot"); track="rl_teacher"; config={"seeds":seeds,"rl_seeds":seeds,"environment_version":"CartPole-v1","training_budget":prereg["pilot_budget"],"target_preregistration_hash":prereg["preregistration_hash"]}
    elif args.phase=="rl-condition":
        if not args.condition: parser.error("--condition is required")
        prereg=json.loads((ROOT/"results"/"ldig_v02"/"rl_teacher"/"rl_target_preregistration.json").read_text()); result=run_rl_teacher_condition(args.condition,prereg); out=ROOT/"results"/"ldig_v02"/"rl_teacher"/"_conditions"; out.mkdir(parents=True,exist_ok=True); path=out/f"{args.condition}.json"; path.write_text(json.dumps(result,indent=2),encoding="utf-8"); print(json.dumps({"condition":args.condition,"path":str(path),"summary":result["summary"]},indent=2)); return
    elif args.phase=="rl-finalize":
        prereg=json.loads((ROOT/"results"/"ldig_v02"/"rl_teacher"/"rl_target_preregistration.json").read_text()); names=["R0_STANDARD_RL","R1_RANDOM_CURRICULUM","R2_LLM_TEACHER","R3_ACRE_TEACHER","R4_LLM_PLUS_ACRE"]; base=ROOT/"results"/"ldig_v02"/"rl_teacher"/"_conditions"; condition_results=[json.loads((base/f"{name}.json").read_text()) for name in names]; result=finalize_rl_teacher(condition_results,prereg); seeds=prereg["comparison_seeds"]; representation={"policy":"MlpPolicy","algorithm":"PPO","version":"sb3-ppo-cartpole-v2"}; dataset=rl_dataset_manifest(seeds,"fresh-comparison"); track="rl_teacher"; config={"seeds":seeds,"rl_seeds":seeds,"environment_version":"CartPole-v1","training_budget":prereg["comparison_budget"],"target_preregistration_hash":prereg["preregistration_hash"]}
    elif args.phase=="discovery-teacher-finalize":
        prereg=json.loads((ROOT/"results"/"ldig_v02"/"rl_teacher"/"rl_target_preregistration.json").read_text()); base=ROOT/"results"/"ldig_v02"/"rl_teacher"/"_conditions"; source=["R0_STANDARD_RL","R2_LLM_TEACHER","R3_ACRE_TEACHER","F3_CLUSTER_TEACHER_WITHOUT_ACRE","F4_DISCOVERY_PLUS_ACRE_TEACHER"]; condition_results=[json.loads((base/f"{name}.json").read_text()) for name in source]; result=finalize_discovery_teacher(condition_results,prereg); seeds=prereg["comparison_seeds"]; representation={"version":"trajectory-weakness-regime-v2","representation_hash":hashlib.sha256(b"trajectory-weakness-regime-v2").hexdigest()}; dataset=rl_dataset_manifest(seeds,"discovery-teacher-ablation"); track="discovery_teacher"; config={"seeds":seeds,"rl_seeds":seeds,"environment_version":"CartPole-v1","training_budget":prereg["comparison_budget"],"target_preregistration_hash":prereg["preregistration_hash"]}
    elif args.phase=="world-model":
        seeds=args.seeds or list(range(1201,1211)); result=run_world_model_economics_v2(seeds); representation={"state":"CartPole vector","world_model":"MLP(5,48,48,4)","version":"ldig-world-v2"}; dataset=rl_dataset_manifest(seeds,"world-model-economics"); track="world_model"; config={"seeds":seeds,"environment_version":"CartPole-v1","training_budget":2500}
    elif args.phase=="discovery-information":
        seeds=args.seeds or list(range(301,401)); result=run_discovery_information_ablation(seeds); representation={"version":"discovered-view-regime-v2","representation_hash":hashlib.sha256(b"discovered-view-regime-v2").hexdigest()}; dataset=information_dataset_manifest(seeds); track="discovery_teacher"; config={"seeds":seeds,"environment_version":"anti-greedy-v2"}
    elif args.phase=="discovery-world-model":
        seeds=args.seeds or [1301]; result=run_discovery_world_model_trust(seeds[0]); representation={"version":"prediction-error-regime-v2","representation_hash":hashlib.sha256(b"prediction-error-regime-v2").hexdigest()}; dataset={"dataset":"learned-world-model-error-traces","dataset_hash":hashlib.sha256(b"learned-world-model-error-traces-v2").hexdigest(),"rows":600}; track="discovery_world_model"; config={"seeds":seeds,"environment_version":"prediction-error-shift-v2","clustering_config":{"method":"K_MEANS","clusters":4}}
    elif args.phase=="transfer":
        seeds=args.seeds or [1401]; result=run_transfer_v2(seeds[0]); representation={"version":"frozen-generic-7d-v2","representation_hash":hashlib.sha256(b"adapter7d-standardize-kmeans4-candidate-verify").hexdigest()}; dataset={"dataset":"acre-rl-perception-transfer","dataset_hash":hashlib.sha256(b"acre-rl-perception-transfer-v2").hexdigest(),"families":3}; track="transfer"; config={"seeds":seeds,"environment_version":"three-family-transfer-v2","clustering_config":{"method":"K_MEANS","clusters":4,"tuned_per_domain":False}}
    else:
        seeds=[]; result={"track":"cs2","status":"BLOCKED_MISSING_DEMO_DATA","hypothesis_verdict":"INCONCLUSIVE","conditions":[],"offline_only":True,"traces":[],"failures":[],"summary":"No locally licensed CS2 demo was supplied; parser support remains ready and no score was fabricated."}; representation={"version":"cs2-round-adapter-v1"}; dataset={"dataset":"none","dataset_hash":None,"blocker":"BLOCKED_MISSING_DEMO_DATA"}; track="cs2"; config={"seeds":[],"environment_version":"offline-cs2-demo"}
    run=write_ldig_run(ROOT/"results"/"ldig_v02",track,result,config,representation,dataset)
    print(json.dumps({"phase":args.phase,"status":result["status"],"verdict":result["hypothesis_verdict"],"run":str(run),"best":result.get("best_condition")},indent=2))


if __name__=="__main__": main()
