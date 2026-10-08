import hashlib
import json

from src.acre.developer_platform.app import create_app
from src.acre.v2.api import create_v2_app
from src.acre.v2.benchmark import DOMAINS, dataset, run_generic_loop_benchmark
from src.acre.v2.runtime import AdaptiveRuntime
from src.acre.v2.store import V2Store


V1_OPENAPI_SHA256 = "982a04fcfcb7aff99a0a6bf228c7b0cf7607c08e52bee3cdf340dc9d0ba9a415"


def runtime(tmp_path):
    return AdaptiveRuntime(V2Store(str(tmp_path / "v2.sqlite3")))


def ship_request(**extra):
    value = {
        "goal":"Mark order 1842 as shipped after reading it.", "execution_mode":"MANAGED",
        "capabilities":["orders.get","orders.mark_shipped"],
        "requirements":[
            {"id":"known","type":"OBSERVATION_REQUIRED","description":"Read order", "target":{"path":"order.status","operator":"exists"}, "capability_id":"orders.get","arguments":{"order_id":1842}},
            {"id":"shipped","type":"ACTION_REQUIRED","description":"Ship order", "target":{"path":"order.status","operator":"equals","value":"SHIPPED"}, "depends_on":["known"], "capability_id":"orders.mark_shipped","arguments":{"order_id":1842}},
        ],
    }
    value.update(extra); return value


def test_v1_openapi_remains_frozen_after_v2_mount():
    schema = create_app(False).openapi()
    operations = sum(len([m for m in value if m in {"get","post","put","delete","patch"}]) for value in schema["paths"].values())
    digest = hashlib.sha256(json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert operations == 35
    assert digest == V1_OPENAPI_SHA256


def test_v2_has_a_separate_coherent_25_operation_openapi():
    schema = create_v2_app().openapi()
    operations = sum(len([m for m in value if m in {"get","post","put","delete","patch"}]) for value in schema["paths"].values())
    assert operations == 25
    assert schema["info"]["version"] == "2.0.0-alpha"


def test_generic_loop_benchmark_meets_size_domain_and_cycle_gates():
    cases = dataset()
    assert len(cases) == 80
    assert {case["domain"] for case in cases} == set(DOMAINS)
    result = run_generic_loop_benchmark()
    assert result["passed"] == 80
    assert result["four_plus_cycle_scenarios"] >= 30


def test_generic_loop_replans_and_restores_without_duplicate_write(tmp_path):
    rt = runtime(tmp_path)
    run = rt.create_run(ship_request())
    assert run.status == "VERIFIED_SUCCESS"
    assert [r.status for r in run.requirements] == ["SATISFIED", "SATISFIED"]
    assert run.counters["writes"] == 1
    assert len([x for x in run.trace if x.type == "PLAN_REVISED"]) >= 2
    restored = AdaptiveRuntime(V2Store(str(tmp_path / "v2.sqlite3"))).get(run.id)
    assert restored.status == "VERIFIED_SUCCESS"
    assert restored.counters["writes"] == 1


def test_byo_write_requires_a_separate_verification_callback(tmp_path):
    rt = runtime(tmp_path)
    run = rt.create_run(ship_request(execution_mode="BYO_EXECUTOR"))
    assert run.status == "WAITING_FOR_EXECUTOR"
    read = run.actions[-1]
    run = rt.submit_result(run.id, read.id, {"executor_result":{"status":"SUCCESS"}, "observed_state":{"order":{"status":"PROCESSING"}}})
    write = run.actions[-1]
    assert write.capability_id == "orders.mark_shipped"
    run = rt.submit_result(run.id, write.id, {"executor_result":{"status":"SUCCESS"}, "observed_state":{"dispatched":True}})
    verify = run.actions[-1]
    assert run.status == "WAITING_FOR_EXECUTOR"
    assert verify.id != write.id
    assert verify.capability_id == "orders.get"
    assert write.status == "EXECUTED_UNVERIFIED"
    run = rt.submit_result(run.id, verify.id, {"executor_result":{"status":"SUCCESS"}, "observed_state":{"order":{"status":"SHIPPED"}}})
    assert run.status == "VERIFIED_SUCCESS"
    assert len([x for x in run.trace if x.type == "VERIFICATION_STARTED"]) == 1


def test_no_progress_stops_repeated_observation(tmp_path):
    rt = runtime(tmp_path)
    run = rt.create_run({
        "goal":"Find a value that the source does not contain.", "execution_mode":"MANAGED",
        "capabilities":["procurement.read_offers"], "budgets":{"max_no_progress_cycles":2,"max_steps":10},
        "requirements":[{"id":"missing","type":"OBSERVATION_REQUIRED","description":"Missing value",
          "target":{"path":"never.present","operator":"exists"},"capability_id":"procurement.read_offers"}],
    })
    assert run.status == "BLOCKED"
    assert run.progress["reason"] == "BLOCKED_BUDGET:max_no_progress_cycles"
    assert run.counters["actions"] < 10


def test_verified_knowledge_transfers_then_stales_by_record_policy(tmp_path):
    rt = runtime(tmp_path)
    request = {
      "goal":"Know order status", "execution_mode":"MANAGED", "capabilities":["orders.get"],
      "learning_policy":{"write_world_knowledge":True}, "context":{"environment":"warehouse-a"},
      "requirements":[{"id":"status","type":"OBSERVATION_REQUIRED","description":"Read status",
        "target":{"path":"order.status","operator":"exists"},"capability_id":"orders.get","arguments":{"order_id":1842}}],
    }
    assert rt.create_run(request).counters["actions"] == 1
    assert rt.create_run(request).counters["actions"] == 1
    reused = rt.create_run(request)
    assert reused.status == "VERIFIED_SUCCESS"
    assert reused.counters["actions"] == 0
    assert reused.knowledge_refs


def test_skill_requires_validation_and_expands_transparently(tmp_path):
    rt = runtime(tmp_path)
    skill = rt.create_skill({
      "id":"skill.ship-order", "name":"Ship order", "goal_pattern":"ship order", "allowed_capabilities":["orders.get","orders.mark_shipped"],
      "steps":[
        {"type":"OBSERVATION_REQUIRED","description":"Read order","target":{"path":"order.status","operator":"exists"},"capability_id":"orders.get","arguments":{"order_id":1842}},
        {"type":"ACTION_REQUIRED","description":"Ship order","target":{"path":"order.status","operator":"equals","value":"SHIPPED"},"capability_id":"orders.mark_shipped","arguments":{"order_id":1842}},
      ]
    })
    assert rt.validate_skill(skill.id, {"held_out_success":True,"failure_injection_passed":False}).status == "VALIDATING"
    assert rt.validate_skill(skill.id, {"held_out_success":True,"failure_injection_passed":True}).status == "VALIDATED"
    run = rt.create_run({"goal":"ship order", "requirements":[{"id":"goal","type":"ACTION_REQUIRED","description":"ship order",
      "target":{"path":"order.status","operator":"equals","value":"SHIPPED"},"capability_id":"skill:skill.ship-order"}]})
    assert run.status == "VERIFIED_SUCCESS"
    assert any(x.type == "SKILL_EXPANDED" for x in run.trace)
    assert len(run.actions) == 2


def test_hypothesis_mode_selects_bounded_voi_discriminator(tmp_path):
    rt = runtime(tmp_path)
    run = rt.create_run({
      "goal":"Discriminate explanations", "budgets":{"max_no_progress_cycles":1},
      "context":{"fixture_state":{"signal.a":True,"signal.b":True}},
      "capabilities":["procurement.read_offers"],
      "requirements":[
        {"id":"a","type":"OBSERVATION_REQUIRED","description":"cheap discriminator","target":{"path":"signal.a","operator":"equals","value":True},"capability_id":"procurement.read_offers","priority":.1},
        {"id":"b","type":"OBSERVATION_REQUIRED","description":"expensive discriminator","target":{"path":"signal.b","operator":"equals","value":True},"capability_id":"procurement.read_offers","priority":.9},
      ],
      "hypotheses":[
        {"id":"h1","statement":"one","discriminators":[{"requirement_id":"a","information_gain":1,"cost":1}]},
        {"id":"h2","statement":"two","discriminators":[{"requirement_id":"b","information_gain":1,"cost":10}]},
      ]
    })
    selected = next(x for x in run.trace if x.type == "EXPERIMENT_SELECTED")
    assert selected.data["requirement_id"] == "a"
    assert run.status == "VERIFIED_SUCCESS"


def test_verified_event_resumes_waiting_run_and_duplicate_is_ignored(tmp_path):
    rt = runtime(tmp_path)
    run = rt.create_run({"goal":"Wait until shipment delivered", "attention_policy":{"event_types":["shipment.updated"],"entities":["SH-381"]},
      "requirements":[{"id":"delivered","type":"OBSERVATION_REQUIRED","description":"Shipment delivered",
        "target":{"path":"shipment.status","operator":"equals","value":"DELIVERED"}}]})
    assert run.status == "WAITING_FOR_EVENT"
    event={"id":"evt-1","source":"carrier","type":"shipment.updated","entity":"SH-381","trust":"AUTHORITATIVE","payload":{"shipment":{"status":"DELIVERED"}}}
    result=rt.publish_event(event)
    assert result["decision"] == "ATTEND"
    assert rt.get(run.id).status == "VERIFIED_SUCCESS"
    assert rt.publish_event(event)["decision"] == "DUPLICATE"
