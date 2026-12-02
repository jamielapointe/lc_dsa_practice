"""Pydantic data models for LeetCode MCP server."""

from pydantic import BaseModel, ConfigDict, Field


class ProblemMetadata(BaseModel):
    """Metadata and descriptive fields for a LeetCode problem.

    Attributes:
        frontend_id: The problem number as seen on LeetCode (e.g. 2).
        question_id: Internal LeetCode question ID.
        title: Official problem title (e.g. 'Add Two Numbers').
        slug: URL title slug (e.g. 'add-two-numbers').
        difficulty: Problem difficulty: Easy, Medium, or Hard.
        is_paid_only: Whether the problem requires LeetCode Premium.
        topic_tags: Associated topic tags.
        hints: Official problem hints if available.
    """

    model_config = ConfigDict(frozen=True)

    frontend_id: int = Field(
        description="The problem number as seen on LeetCode (e.g. 2)"
    )
    question_id: int = Field(description="Internal LeetCode question ID")
    title: str = Field(description="Official problem title (e.g. 'Add Two Numbers')")
    slug: str = Field(description="URL title slug (e.g. 'add-two-numbers')")
    difficulty: str = Field(description="Problem difficulty: Easy, Medium, or Hard")
    is_paid_only: bool = Field(
        description="Whether the problem requires LeetCode Premium"
    )
    topic_tags: list[str] = Field(
        default_factory=list,
        description="Associated topic tags",
    )
    hints: list[str] = Field(
        default_factory=list,
        description="Official problem hints if available",
    )

    @property
    def slug_snake(self) -> str:
        """Slug converted to snake_case for C++/Python/Rust/Go file and target naming."""
        return self.slug.replace("-", "_")

    @property
    def header_filename(self) -> str:
        """Canonical C++ header filename (e.g. 'add_two_numbers.hpp')."""
        return f"{self.slug_snake}.hpp"

    @property
    def source_filename(self) -> str:
        """Canonical C++ source filename (e.g. 'add_two_numbers.cpp')."""
        return f"{self.slug_snake}.cpp"

    @property
    def test_filename(self) -> str:
        """Canonical Google Test filename (e.g. 'add_two_numbers_test.cpp')."""
        return f"{self.slug_snake}_test.cpp"

    @property
    def python_module_filename(self) -> str:
        """Canonical Python module filename (e.g. 'add_two_numbers.py')."""
        return f"{self.slug_snake}.py"

    @property
    def python_test_filename(self) -> str:
        """Canonical pytest filename (e.g. 'test_add_two_numbers.py')."""
        return f"test_{self.slug_snake}.py"

    @property
    def rust_module_filename(self) -> str:
        """Canonical Rust module filename (e.g. 'add_two_numbers.rs')."""
        return f"{self.slug_snake}.rs"

    @property
    def rust_test_filename(self) -> str:
        """Canonical Rust test filename (e.g. 'add_two_numbers_test.rs')."""
        return f"{self.slug_snake}_test.rs"

    @property
    def go_package_name(self) -> str:
        """Canonical lowercase single-word Go package name without underscores (e.g. 'addtwonumbers')."""
        return self.slug.replace("-", "")

    @property
    def go_module_filename(self) -> str:
        """Canonical Go source filename (e.g. 'add_two_numbers.go')."""
        return f"{self.slug_snake}.go"

    @property
    def go_test_filename(self) -> str:
        """Canonical Go test filename (e.g. 'add_two_numbers_test.go')."""
        return f"{self.slug_snake}_test.go"


class ProblemDetails(ProblemMetadata):
    """Full problem data including Markdown description, snippets, and test cases.

    Attributes:
        description_markdown: Clean Markdown converted from HTML problem description.
        cpp_snippet: Official LeetCode C++ starter code snippet.
        python_snippet: Official LeetCode Python 3 starter code snippet (empty if unavailable).
        rust_snippet: Official LeetCode Rust starter code snippet (empty if unavailable).
        go_snippet: Official LeetCode Go starter code snippet (empty if unavailable).
        sample_test_case: Raw default sample test case string.
        example_test_cases: Parsed example input test cases.
        constraints: Extracted problem constraints preserving mathematical formatting.
    """

    description_markdown: str = Field(
        description="Clean Markdown converted from HTML problem description"
    )
    cpp_snippet: str = Field(description="Official LeetCode C++ starter code snippet")
    python_snippet: str = Field(
        default="",
        description="Official LeetCode Python 3 starter code snippet",
    )
    rust_snippet: str = Field(
        default="",
        description="Official LeetCode Rust starter code snippet",
    )
    go_snippet: str = Field(
        default="",
        description="Official LeetCode Go starter code snippet",
    )
    sample_test_case: str = Field(description="Raw default sample test case string")
    example_test_cases: list[str] = Field(
        default_factory=list,
        description="Parsed example input test cases",
    )
    constraints: list[str] = Field(
        default_factory=list,
        description="Extracted problem constraints",
    )
