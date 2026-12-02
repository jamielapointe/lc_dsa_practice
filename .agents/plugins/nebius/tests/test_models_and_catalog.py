"""Unit tests for `nebius_prep.models` and `nebius_prep.catalog`."""

from typing import cast

import pytest

from nebius_prep.catalog import (
    CURATED_MOCK_PAIRS,
    NEBIUS_PROBLEM_CATALOG,
    PREMIUM_AUTH_NOTE,
    build_mock_pair,
    language_support_note,
    list_problems,
    recommend_problems,
    select_mock_pair,
)
from nebius_prep.models import (
    PROBLEM_CATEGORIES,
    TARGET_LANGUAGES,
    CodeSnippet,
    InterviewerTrap,
    MarkdownTable,
    TargetLanguage,
)


_EXPECTED_PREMIUM_IDS: frozenset[int] = frozenset({
    186,
    252,
    253,
    261,
    269,
    271,
    323,
    340,
    359,
    362,
    588,
    759,
    1060,
    1136,
    1188,
    1242,
})


@pytest.mark.unit
class TestCatalogAndModels:
    """Validates problem catalog invariants, Premium support, seeding, and serialization."""

    def test_catalog_covers_free_and_premium_problems_across_six_categories(
        self,
    ) -> None:
        """Catalog contains 48 Free + 16 LeetCode Premium problems across 6 categories."""
        assert len(NEBIUS_PROBLEM_CATALOG) == 64
        seen_ids: set[int] = set()
        seen_slugs: set[str] = set()
        categories_seen = {entry.category for entry in NEBIUS_PROBLEM_CATALOG}

        assert categories_seen == set(PROBLEM_CATEGORIES)
        for entry in NEBIUS_PROBLEM_CATALOG:
            assert entry.frontend_id not in seen_ids
            assert entry.slug not in seen_slugs
            seen_ids.add(entry.frontend_id)
            seen_slugs.add(entry.slug)
            assert entry.rounds

        free_entries = [
            item for item in NEBIUS_PROBLEM_CATALOG if not item.is_paid_only
        ]
        paid_entries = [item for item in NEBIUS_PROBLEM_CATALOG if item.is_paid_only]
        assert len(free_entries) == 48
        assert len(paid_entries) == 16
        assert {item.frontend_id for item in paid_entries} == _EXPECTED_PREMIUM_IDS
        assert {item.category for item in free_entries} == set(PROBLEM_CATEGORIES)
        assert {item.category for item in paid_entries} == set(PROBLEM_CATEGORIES)
        assert "LEETCODE_SESSION" in PREMIUM_AUTH_NOTE

    def test_filtering_default_includes_paid_and_free_only_excludes_paid(self) -> None:
        """Default queries include Premium problems while `include_paid=False` filters cleanly."""
        all_items = list_problems()
        free_items = list_problems(include_paid=False)
        assert len(all_items) == 64
        assert len(free_items) == 48
        assert any(item.is_paid_only for item in all_items)
        assert all(item.is_paid_only is False for item in free_items)

        r2_hards = list_problems(interview_round=2, difficulty="Hard")
        assert len(r2_hards) >= 11
        assert all(p.difficulty == "Hard" and 2 in p.rounds for p in r2_hards)

        default_picks = recommend_problems(count=5)
        assert any(p.is_paid_only for p in default_picks)

        free_picks = recommend_problems(count=10, include_paid=False)
        assert len(free_picks) == 10
        assert all(p.is_paid_only is False for p in free_picks)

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

        easy_r1 = recommend_problems(interview_round=1, difficulty="Easy", count=3)
        assert {item.frontend_id for item in easy_r1} == {88, 252, 359}
        free_easy_r1 = recommend_problems(
            interview_round=1,
            difficulty="Easy",
            include_paid=False,
            count=3,
        )
        assert [item.frontend_id for item in free_easy_r1] == [88]

    def test_recommend_invalid_inputs_raise_value_error(self) -> None:
        """Invalid count or impossible filter combinations raise ValueError."""
        with pytest.raises(ValueError, match="count must be >= 1"):
            recommend_problems(count=0)

        with pytest.raises(ValueError, match="No Nebius problems matched"):
            recommend_problems(
                category="sliding-window",
                difficulty="Easy",
                include_paid=False,
            )

        with pytest.raises(ValueError, match="No Nebius problems matched"):
            recommend_problems(interview_round=2, difficulty="Easy")

    @pytest.mark.parametrize("lang", TARGET_LANGUAGES)
    def test_mock_pair_across_all_target_languages(self, lang: str) -> None:
        """Mock pair returns 1 Medium + 1 Hard with exact /leetcode-setup prompts."""
        target_lang = cast("TargetLanguage", lang)
        default_pair = select_mock_pair(language=target_lang)
        assert (
            default_pair.problem_one.is_paid_only
            or default_pair.problem_two.is_paid_only
        )

        pair = build_mock_pair(
            language=target_lang,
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

        free_pair = select_mock_pair(
            language=target_lang,
            include_paid=False,
            seed=42,
        )
        assert free_pair.problem_one.is_paid_only is False
        assert free_pair.problem_two.is_paid_only is False

        go_note = language_support_note("go")
        assert "Go 1.27+" in go_note
        assert "1.27.4" in go_note
        assert "/leetcode-setup" in go_note
        assert "src/go/leet_code/<slug_snake>/" in go_note
        assert "nebius-coding-proctor" in go_note
        assert "nebius-prep" in go_note

    def test_curated_mock_pairs_including_premium_pairs(self) -> None:
        """All 10 curated Round 2 pairs (R2-P1..R2-P10) resolve cleanly and enforce free-only."""
        assert len(CURATED_MOCK_PAIRS) == 10
        pair_p7 = select_mock_pair(language="python", pair_id="r2-p7")
        assert (pair_p7.problem_one.frontend_id, pair_p7.problem_two.frontend_id) == (
            186,
            269,
        )
        pair_p8 = select_mock_pair(language="cpp", pair_id="R2-P8")
        assert (pair_p8.problem_one.frontend_id, pair_p8.problem_two.frontend_id) == (
            362,
            588,
        )
        pair_p9 = select_mock_pair(language="rust", pair_id="R2-P9")
        assert (pair_p9.problem_one.frontend_id, pair_p9.problem_two.frontend_id) == (
            253,
            759,
        )
        pair_p10 = select_mock_pair(language="go", pair_id="R2-P10")
        assert (pair_p10.problem_one.frontend_id, pair_p10.problem_two.frontend_id) == (
            271,
            1242,
        )

        free_curated = select_mock_pair(
            language="python",
            pair_id="R2-P1",
            include_paid=False,
        )
        assert free_curated.problem_one.is_paid_only is False
        assert free_curated.problem_two.is_paid_only is False

        with pytest.raises(ValueError, match="includes LeetCode Premium problems"):
            select_mock_pair(pair_id="R2-P7", include_paid=False)

        with pytest.raises(ValueError, match="Unknown pair_id"):
            select_mock_pair(pair_id="R2-P99")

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
