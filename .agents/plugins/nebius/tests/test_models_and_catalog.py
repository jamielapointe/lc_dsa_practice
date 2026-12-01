"""Unit tests for `nebius_prep.models` and `nebius_prep.catalog`."""

from typing import cast

import pytest

from nebius_prep.catalog import (
    NEBIUS_PROBLEM_CATALOG,
    build_mock_pair,
    language_support_note,
    list_problems,
    recommend_problems,
)
from nebius_prep.models import (
    PROBLEM_CATEGORIES,
    TARGET_LANGUAGES,
    CodeSnippet,
    InterviewerTrap,
    MarkdownTable,
    TargetLanguage,
)


@pytest.mark.unit
class TestCatalogAndModels:
    """Validates problem catalog invariants, deterministic seeding, and serialization."""

    def test_all_catalog_problems_are_free_and_cover_six_categories(self) -> None:
        """Every problem in the catalog must be non-premium and uniquely keyed."""
        assert len(NEBIUS_PROBLEM_CATALOG) >= 30
        seen_ids: set[int] = set()
        seen_slugs: set[str] = set()
        categories_seen = {entry.category for entry in NEBIUS_PROBLEM_CATALOG}

        assert categories_seen == set(PROBLEM_CATEGORIES)
        for entry in NEBIUS_PROBLEM_CATALOG:
            assert entry.is_paid_only is False
            assert entry.frontend_id not in seen_ids
            assert entry.slug not in seen_slugs
            seen_ids.add(entry.frontend_id)
            seen_slugs.add(entry.slug)
            assert entry.rounds

    def test_filtering_and_deterministic_recommend(self) -> None:
        """Filtering by round, category, difficulty, and seed behaves reproducibly."""
        r2_hards = list_problems(interview_round=2, difficulty="Hard")
        assert len(r2_hards) >= 6
        assert all(p.difficulty == "Hard" and 2 in p.rounds for p in r2_hards)

        pick_a = recommend_problems(
            interview_round=2,
            category="sliding-window",
            count=2,
            seed=99,
        )
        pick_b = recommend_problems(
            interview_round=2,
            category="sliding-window",
            count=2,
            seed=99,
        )
        assert pick_a == pick_b
        assert len(pick_a) == 2

        unseeded = recommend_problems(interview_round=1, count=1)
        assert len(unseeded) == 1

    def test_recommend_invalid_inputs_raise_value_error(self) -> None:
        """Invalid count or impossible filter combinations raise ValueError."""
        with pytest.raises(ValueError, match="count must be >= 1"):
            recommend_problems(count=0)

        with pytest.raises(ValueError, match="No free Nebius problems matched"):
            recommend_problems(interview_round=1, difficulty="Easy")

    @pytest.mark.parametrize("lang", TARGET_LANGUAGES)
    def test_mock_pair_across_all_target_languages(self, lang: str) -> None:
        """Mock pair returns 1 Medium + 1 Hard with exact /leetcode-setup prompts."""
        pair = build_mock_pair(
            language=cast("TargetLanguage", lang),
            seed=42,
        )
        assert pair.problem_one.difficulty == "Medium"
        assert pair.problem_two.difficulty == "Hard"
        assert pair.problem_one.category != pair.problem_two.category
        assert (
            pair.problem_one.leetcode_setup_prompt(pair.language)
            == f"/leetcode-setup {pair.problem_one.slug} {lang}"
        )
        payload = pair.to_dict()
        assert payload["language"] == lang
        assert "upcoming" in language_support_note(
            "go"
        ) or "Go 1.24+" in language_support_note("go")

    def test_category_constrained_mock_pair_and_artifact_serialization(self) -> None:
        """Category-filtered mock pairs and corpus model `.to_dict()` serialize cleanly."""
        pair = build_mock_pair(language="rust", category="systems-design-ds", seed=7)
        assert pair.problem_one.category == "systems-design-ds"
        assert pair.problem_two.category == "systems-design-ds"

        tbl = MarkdownTable(
            headers=("Tool", "Signature"),
            rows=(("ss -tin", "cwnd:10"),),
            classification="command_output",
            line_start=12,
        )
        snip = CodeSnippet(language="bash", code="ibstat", line_start=20)
        trap = InterviewerTrap(
            title="Trap 1",
            question="Why?",
            answer_summary="Because IOMMU.",
            source_heading="Module 4",
        )
        assert tbl.to_dict()["classification"] == "command_output"
        assert snip.to_dict()["language"] == "bash"
        assert trap.to_dict()["title"] == "Trap 1"
