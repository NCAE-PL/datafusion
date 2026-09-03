"""String similarity helpers used by the BDOT/CEEB address join."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class NGramConfig:
    """Configuration for one n-gram representation."""

    n: int
    weight: float
    threshold: float


class NGramCosineMatcher:
    """Find the closest candidate using weighted n-gram cosine distance."""

    def __init__(self, configs: Iterable[NGramConfig]) -> None:
        self.configs = tuple(configs)
        if not self.configs:
            raise ValueError("At least one n-gram configuration is required")
        self.candidates: list[str] = []
        self._vectors: list[list[tuple[Counter[str], float]]] = []

    @staticmethod
    def _vector(value: str, n: int) -> tuple[Counter[str], float]:
        grams = Counter(value.lower()[i : i + n] for i in range(len(value) - n + 1))
        norm = sqrt(sum(count * count for count in grams.values()))
        return grams, norm

    @staticmethod
    def _distance(left: tuple[Counter[str], float], right: tuple[Counter[str], float]) -> float:
        left_counts, left_norm = left
        right_counts, right_norm = right
        if not left_norm or not right_norm:
            return 1.0
        smaller, larger = (
            (left_counts, right_counts) if len(left_counts) <= len(right_counts) else (right_counts, left_counts)
        )
        dot = sum(count * larger.get(gram, 0) for gram, count in smaller.items())
        return 1.0 - dot / (left_norm * right_norm)

    def fit(self, candidates: Iterable[str]) -> NGramCosineMatcher:
        self.candidates = list(dict.fromkeys(str(candidate) for candidate in candidates if candidate is not None))
        self._vectors = [
            [self._vector(candidate, config.n) for candidate in self.candidates] for config in self.configs
        ]
        return self

    def best_match(self, query: str) -> tuple[str | None, float]:
        if query is None or not self.candidates:
            return None, 1.0
        query_vectors = [self._vector(query, config.n) for config in self.configs]
        best_candidate: str | None = None
        best_score = float("inf")
        for index, candidate in enumerate(self.candidates):
            distances = [
                self._distance(query_vector, vectors[index])
                for query_vector, vectors in zip(query_vectors, self._vectors)
            ]
            if not any(distance <= config.threshold for distance, config in zip(distances, self.configs)):
                continue
            weight_total = sum(config.weight for config in self.configs)
            score = sum(distance * config.weight for distance, config in zip(distances, self.configs)) / weight_total
            if score < best_score:
                best_candidate, best_score = candidate, score
        return best_candidate, best_score
