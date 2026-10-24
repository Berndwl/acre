"""Interactive simulation loop for task clarification."""

from __future__ import annotations

from typing import List, Optional

from .contracts import (
    CandidateConfiguration,
    ClarificationTask,
    QuestionAction,
    ResolutionStatus,
    SimulationResult,
    StepRecord,
)
from .graph_engine import ConstraintGraph
from .oracle import UserOracle
from .selectors import BaseQuestionSelector


class ClarificationSimulator:
    """Executes clarification dialogue turns between a question selector and a user oracle."""

    def __init__(self, max_turns: int = 5):
        self.max_turns = max_turns

    def run_task(
        self,
        task: ClarificationTask,
        selector: BaseQuestionSelector,
        oracle: UserOracle,
    ) -> SimulationResult:
        graph = ConstraintGraph(task)
        turns = 0
        total_cost = 0.0
        irrelevant_questions = 0
        redundant_questions = 0
        step_records: List[StepRecord] = []
        final_status = ResolutionStatus.BUDGET_EXCEEDED
        final_config: Optional[CandidateConfiguration] = None

        true_schema = task.schemas.get(task.true_configuration.schema_id)
        true_relevant_fields = set(true_schema.required_fields + true_schema.optional_fields) if true_schema else set()

        while turns < self.max_turns:
            # Check if resolved
            if graph.is_resolved():
                final_status = ResolutionStatus.RESOLVED
                final_config = graph.get_remaining_candidates()[0]
                break

            rem_before = graph.get_remaining_candidates()
            if not rem_before:
                # Contradiction reached / 0 candidates valid
                final_status = ResolutionStatus.ABSTAINED_INCONSISTENCY
                break

            unresolved_fields = graph.get_unresolved_fields()
            if not unresolved_fields:
                if len(rem_before) == 1:
                    final_status = ResolutionStatus.RESOLVED
                    final_config = rem_before[0]
                else:
                    # Ambiguity cannot be resolved further with known fields
                    final_status = ResolutionStatus.ABSTAINED_INCONSISTENCY
                break

            # Select question
            question = selector.select_question(graph, unresolved_fields)
            if not question:
                final_status = ResolutionStatus.ABSTAINED_INCONSISTENCY
                break

            turns += 1
            total_cost += question.cost

            # Check relevancy and redundancy
            is_irrelevant = question.field_id not in true_relevant_fields
            if is_irrelevant:
                irrelevant_questions += 1

            # Redundant if all remaining candidates already had the exact same value for this field
            vals_in_rem = {c.field_values.get(question.field_id) for c in rem_before}
            is_redundant = len(vals_in_rem) <= 1
            if is_redundant:
                redundant_questions += 1

            # Obtain answer from oracle
            answer = oracle.answer(question)

            if answer is None or answer == "UNKNOWN" or answer == "__N_A__":
                # User skips or field not applicable
                # We record step and continue
                rem_after = rem_before
            else:
                graph.apply_observation(question.field_id, answer)
                rem_after = graph.get_remaining_candidates()

            step_records.append(
                StepRecord(
                    turn=turns,
                    question=question,
                    user_response=answer,
                    remaining_candidates_before=len(rem_before),
                    remaining_candidates_after=len(rem_after),
                    is_irrelevant_to_true_schema=is_irrelevant,
                    is_redundant=is_redundant,
                )
            )

            if not rem_after:
                # User's answer conflicted with all known candidates -> abstain
                final_status = ResolutionStatus.ABSTAINED_INCONSISTENCY
                break

        # Check post-conditions
        if final_status == ResolutionStatus.RESOLVED and final_config is not None:
            is_correct = (final_config.id == task.true_configuration.id)
        else:
            is_correct = False

        # Guard against premature execution:
        # If an agent claimed resolution when multiple candidates remained or wrong config
        rem_final = graph.get_remaining_candidates()
        if final_status == ResolutionStatus.RESOLVED and len(rem_final) > 1:
            final_status = ResolutionStatus.PREMATURE_EXECUTION
            is_correct = False

        return SimulationResult(
            task_id=task.id,
            selector_name=selector.name,
            status=final_status,
            turns=turns,
            total_cost=round(total_cost, 2),
            irrelevant_questions=irrelevant_questions,
            redundant_questions=redundant_questions,
            final_selected_config=final_config,
            is_correct=is_correct,
            steps=step_records,
        )
