"""String similarity helpers used by the BDOT/CEEB address join."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from math import sqrt


@dataclass(frozen=True)
class NGramConfig:
    """Configure one n-gram component of weighted cosine-distance matching.

    Attributes:
        n: N-gram length used to build frequency vectors.
        weight: Contribution of this component to the combined distance score.
        threshold: Maximum component distance that can admit a candidate.
    """

    n: int
    weight: float
    threshold: float


class NGramCosineMatcher:
    """Match strings using a weighted combination of n-gram cosine distances.

    Attributes:
        configs: N-gram configurations used by the matcher.
        candidates: Deduplicated candidate strings supplied to ``fit``.
    """

    def __init__(self, configs: Iterable[NGramConfig]) -> None:
        """Initialize the matcher with weighted n-gram configurations.

        Args:
            configs: N-gram sizes, weights and acceptance thresholds.

        Raises:
            ValueError: If no n-gram configuration is provided.
        """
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
        """Store candidates and precompute their n-gram vectors.

        Args:
            candidates: Candidate values to deduplicate and index. ``None`` values are ignored.

        Returns:
            This matcher instance.
        """
        self.candidates = list(dict.fromkeys(str(candidate) for candidate in candidates if candidate is not None))
        self._vectors = [
            [self._vector(candidate, config.n) for candidate in self.candidates] for config in self.configs
        ]
        return self

    def best_match(self, query: str) -> tuple[str | None, float]:
        """Find the candidate with the lowest eligible weighted distance.

        Args:
            query: Value to compare with fitted candidates.

        Returns:
            The best candidate and its weighted distance. Returns ``(None, 1.0)`` when no candidates are available,
            and ``(None, inf)`` when candidates exist but none passes an n-gram threshold.

        Raises:
            ZeroDivisionError: If the sum of configured weights is zero and a candidate passes a threshold.
        """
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
