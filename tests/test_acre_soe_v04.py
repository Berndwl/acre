from src.acre.benchmarks.agents.qwen_plan_executor import AdaptiveACREAgent


CID = "MINE:block_01:mine_block_01"


def outcome(value, expected="quartz", context="same-preconditions", **extra):
    data = {
        "success": True,
        "observed_outcome": value,
        "expected_outcome": expected,
        "context_fingerprint": context,
        "game_time": 100,
    }
    data.update(extra)
    return data


def observe(agent, data):
    agent._update_epistemic_state(
        CID, "MINE", "block_01", "mine_block_01", data,
        {"inventory": {}}, {"goal_item": "heart_of_the_sea"},
    )


def test_two_legitimate_outcomes_preserve_operation_and_promote_model():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    observe(agent, outcome("brick"))
    model = agent.operation_outcome_models["mine_block_01"]["same-preconditions"]
    assert model["observed_outcomes"] == {"quartz": 1, "brick": 1}
    assert model["deterministic_status"] == "MULTI_OUTCOME_OBSERVED"
    assert agent.hypotheses[CID]["belnap"] == "TRUE"
    assert agent.stochastic_resample_operation == "mine_block_01"


def test_one_surprise_is_evidence_not_immediate_causal_invalidation():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    surprise = outcome("brick")
    observe(agent, surprise)
    assert surprise["stochastic_surprise"] is True
    assert agent.hypotheses[CID]["belnap"] == "TRUE"
    assert agent.skill_store[CID].get("status") != "INVALIDATED"


def test_repeated_alternation_is_multi_outcome_and_bounded():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True, max_stochastic_resamples=2)
    for value in ("quartz", "brick", "quartz", "brick"):
        observe(agent, outcome(value))
    model = agent.operation_outcome_models["mine_block_01"]["same-preconditions"]
    assert model["deterministic_status"] == "MULTI_OUTCOME_OBSERVED"
    assert all(event["resample_index"] <= 2 for event in agent.stochastic_resampling_events)


def test_resampling_never_exceeds_configured_bound():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True, max_stochastic_resamples=2)
    observe(agent, outcome("quartz"))
    for _ in range(5):
        observe(agent, outcome("brick"))
    assert all(event["resample_index"] <= 2 for event in agent.stochastic_resampling_events)
    assert agent.stochastic_resample_count <= 2


def test_goal_can_continue_suppresses_unnecessary_resampling():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    observe(agent, outcome("brick", goal_can_continue=True))
    assert agent.stochastic_resample_operation is None


def test_scarce_resource_suppresses_resampling():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    observe(agent, outcome("brick", resample_eligible=False))
    assert agent.stochastic_resample_operation is None


def test_persistence_retains_context_scoped_outcome_evidence():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    observe(agent, outcome("brick"))
    warm = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    warm.load_persistent_memory(agent.export_persistent_memory())
    model = warm.operation_outcome_models["mine_block_01"]["same-preconditions"]
    assert model["observed_outcomes"] == {"quartz": 1, "brick": 1}
    assert model["deterministic_status"] == "MULTI_OUTCOME_OBSERVED"


def test_context_difference_is_not_pooled():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz", context="state-a"))
    observe(agent, outcome("brick", context="state-b"))
    models = agent.operation_outcome_models["mine_block_01"]
    assert set(models) == {"state-a", "state-b"}
    assert all(model["deterministic_status"] != "MULTI_OUTCOME_OBSERVED" for model in models.values())


def test_explicit_world_shift_still_allows_true_drift_detection():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True)
    observe(agent, outcome("quartz"))
    shifted = outcome("brick", causal_change_evidence="server_rule_changed")
    observe(agent, shifted)
    assert shifted["stochastic_drift_candidate"] is True
    assert agent.hypotheses[CID]["belnap"] == "CONTRADICTION"
    assert agent.skill_store[CID]["status"] == "INVALIDATED"


def test_expected_sample_does_not_close_event_before_goal_quantity_is_met():
    agent = AdaptiveACREAgent(enable_stochastic_outcomes=True, max_stochastic_resamples=2)
    agent.last_backward_info = {"goal_path_operations": {"mine_block_01"}}
    scenario = {
        "goal_item": "item_goal",
        "stations": [{"recipes": [{"inputs": {"item_01": 2}}]}],
    }
    agent._update_epistemic_state(CID, "MINE", "block_01", "mine_block_01", outcome("quartz"), {"inventory": {"item_01": 1}}, scenario)
    agent._update_epistemic_state(CID, "MINE", "block_01", "mine_block_01", outcome("brick"), {"inventory": {"item_01": 1, "item_03": 1}}, scenario)
    agent._update_epistemic_state(CID, "MINE", "block_01", "mine_block_01", outcome("quartz"), {"inventory": {"item_01": 1, "item_03": 1}}, scenario)
    assert agent.stochastic_resample_operation == "mine_block_01"
