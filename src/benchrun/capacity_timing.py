from __future__ import annotations

from dataclasses import asdict, dataclass


MAX_INVOCATION_SECONDS = 600.0
SAFETY_FACTOR = 1.20


@dataclass(frozen=True)
class HistoricalRun:
    name: str
    wall_seconds: float
    scoring_forwards: int
    training_seconds: float
    training_steps: int

    @property
    def scoring_seconds_per_forward(self) -> float:
        return (self.wall_seconds - self.training_seconds) / self.scoring_forwards

    @property
    def training_seconds_per_step(self) -> float:
        return self.training_seconds / self.training_steps


@dataclass(frozen=True)
class InvocationEstimate:
    name: str
    units: int
    seconds_per_unit: float
    safety_factor: float
    estimated_seconds: float
    maximum_seconds: float
    passes: bool


HISTORICAL_RUNS = (
    HistoricalRun(
        name="support-rationale-v1",
        wall_seconds=149.24043679500755,
        scoring_forwards=132,
        training_seconds=17.3367 + 7.3528,
        training_steps=128,
    ),
    HistoricalRun(
        name="concise-evidence-v2",
        wall_seconds=132.32688724799664,
        scoring_forwards=176,
        training_seconds=21.7445,
        training_steps=64,
    ),
)


def estimate_phase_b_invocations(
    *,
    training_examples: int = 512,
    training_arms: int = 2,
    development_items: int = 120,
    activation_items: int = 16,
    mutation_items: int = 12,
    scoring_arms: int = 3,
    safety_factor: float = SAFETY_FACTOR,
    maximum_seconds: float = MAX_INVOCATION_SECONDS,
) -> dict[str, object]:
    if (
        min(
            training_examples,
            training_arms,
            development_items,
            activation_items,
            mutation_items,
            scoring_arms,
        )
        < 1
    ):
        raise ValueError("Phase B timing counts must be positive")
    if safety_factor < 1:
        raise ValueError("safety_factor must be at least 1")
    if maximum_seconds <= 0:
        raise ValueError("maximum_seconds must be positive")

    slowest_training = max(run.training_seconds_per_step for run in HISTORICAL_RUNS)
    slowest_scoring = max(run.scoring_seconds_per_forward for run in HISTORICAL_RUNS)

    # Each source example yields two records. With the frozen batch size of two,
    # one epoch is one optimizer step per source example and training arm.
    training_steps = training_examples * training_arms
    scoring_forwards = (development_items + activation_items + mutation_items) * scoring_arms

    training = _estimate(
        "matched-adapter-training",
        units=training_steps,
        seconds_per_unit=slowest_training,
        safety_factor=safety_factor,
        maximum_seconds=maximum_seconds,
    )
    scoring = _estimate(
        "development-content-scoring",
        units=scoring_forwards,
        seconds_per_unit=slowest_scoring,
        safety_factor=safety_factor,
        maximum_seconds=maximum_seconds,
    )
    invocations = [training, scoring]
    return {
        "schema_version": 1,
        "type": "historical-linear-estimate-only",
        "model_calls": 0,
        "generation_calls": 0,
        "hot_benchmark_calls": 0,
        "historical_runs": [
            {
                **asdict(run),
                "scoring_seconds_per_forward": run.scoring_seconds_per_forward,
                "training_seconds_per_step": run.training_seconds_per_step,
            }
            for run in HISTORICAL_RUNS
        ],
        "planned_counts": {
            "training_examples": training_examples,
            "training_arms": training_arms,
            "development_items": development_items,
            "activation_items": activation_items,
            "mutation_items": mutation_items,
            "scoring_arms": scoring_arms,
            "training_steps": training_steps,
            "scoring_forwards": scoring_forwards,
        },
        "safety_factor": safety_factor,
        "maximum_seconds_per_invocation": maximum_seconds,
        "invocations": [asdict(invocation) for invocation in invocations],
        "passes": all(invocation.passes for invocation in invocations),
        "caveat": (
            "Planning estimate only. Phase B must record measured wall time and stop any "
            "invocation that reaches the frozen maximum."
        ),
    }


def _estimate(
    name: str,
    *,
    units: int,
    seconds_per_unit: float,
    safety_factor: float,
    maximum_seconds: float,
) -> InvocationEstimate:
    estimate = units * seconds_per_unit * safety_factor
    return InvocationEstimate(
        name=name,
        units=units,
        seconds_per_unit=seconds_per_unit,
        safety_factor=safety_factor,
        estimated_seconds=estimate,
        maximum_seconds=maximum_seconds,
        passes=estimate <= maximum_seconds,
    )
