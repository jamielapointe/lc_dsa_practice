"""Unit tests for dynamic Markdown reference scanning in `nebius_prep.corpus`."""

from typing import TYPE_CHECKING

import pytest

from nebius_prep.corpus import (
    DEFAULT_REFERENCES_DIR,
    find_section,
    parse_reference_file,
    scan_corpus,
)


if TYPE_CHECKING:
    from pathlib import Path


_SYNTHETIC_DOC = """---
id: gemini-notebook-dropin
title: Gemini Notebook Custom NVLink & BGP Notes
category: networking
tracks:
  - ai-infra
  - networks
---

# Custom NVLink & BGP Field Notes

Opening summary with escaped \\-\\> arrows and \\# markers.

![diagram][image1]

## Module A: Command Reference & Failure Matrix

Use these commands during incident triage.

| Tool & Exact Invocation | Target Fields / Expected Failure Signature | Root Cause |
| :--- | :--- | :--- |
| `ibstat` | State: Down | Optical transceiver link flap |
| `ss -tin` | `rto:1200` | Retransmission stall |

```text
+--------------------+
| Box Diagram | Not a table! |
# Not a heading!
+--------------------+
```

```python
def check_link() -> bool:
    return True
```

| Failure Mode | Root Cause | Automated Remediation |
| :--- | :--- | :--- |
| RoCEv2 PFC Storm | Lossless pause propagation | SONiC pfcwd 200ms drop |

**Interviewer Follow-Up Trap 1: Split-Brain BGP Withdraw** *"Why did naive rollback erase the active route?"* **Answer:** Because reversing Route Distinguishers replayed the withdrawal sequence.

### Interviewer Follow-Up Traps

- **Bifurcated mlx5 DPDK**: Why must you avoid binding ConnectX NICs to vfio-pci for DPDK? **Answer:** NVIDIA mlx5 uses bifurcated rdma-core/DevX; vfio-pci triggers Verbs device not found.
1. **Unquoted Question Trap**: What happens when RLIMIT_MEMLOCK is too low? Pinning RDMA memory fails with out_of_buffer.

## Module A: Command Reference & Failure Matrix

Duplicate heading to verify deterministic `-2` slug disambiguation.

[image1]: <data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAUA>
"""


@pytest.mark.unit
class TestCorpusScanner:
    """Tests Markdown frontmatter, table classification, traps, and drop-in files."""

    def test_synthetic_gemini_notebook_dropin_extraction(self, tmp_path: Path) -> None:
        """Scanner extracts frontmatter, tables, snippets, and traps while ignoring fences/base64."""
        doc_path = tmp_path / "01-notebook-notes.md"
        doc_path.write_text(_SYNTHETIC_DOC, encoding="utf-8")

        # Add a headingless note and malformed-frontmatter note to verify resilience
        (tmp_path / "02-plain-note.md").write_text(
            "---\n- list_frontmatter_not_dict\n---\nPlain body summary text.\n",
            encoding="utf-8",
        )
        (tmp_path / "03-unclosed-fm.md").write_text(
            "---\ntitle: Unclosed\n# Real Heading\nSummary here.\n",
            encoding="utf-8",
        )

        snapshot = scan_corpus(tmp_path)
        assert len(snapshot.documents) == 3
        assert snapshot.total_command_tables == 1
        assert snapshot.total_failure_matrices == 1
        assert snapshot.total_traps == 3
        assert snapshot.total_snippets == 2

        first_doc = snapshot.documents[0]
        assert first_doc.title == "Gemini Notebook Custom NVLink & BGP Notes"
        assert first_doc.frontmatter["id"] == "gemini-notebook-dropin"

        slugs = [sec.section_id for sec in first_doc.sections]
        assert "module-a-command-reference-failure-matrix" in slugs
        assert "module-a-command-reference-failure-matrix-2" in slugs

        found_doc, found_sec = find_section(snapshot, "interviewer-follow-up-traps")
        assert found_doc.file_name == "01-notebook-notes.md"
        assert len(found_sec.interviewer_traps) == 2

        _, sub_sec = find_section(snapshot, "Command Reference")
        assert "->" in first_doc.sections[0].summary

        serialized = snapshot.to_dict()
        assert serialized["document_count"] == 3
        assert str(sub_sec.to_dict()["heading"]).startswith("Module A")

    def test_missing_paths_and_queries_raise_clean_errors(self, tmp_path: Path) -> None:
        """Missing files/directories and unmatched section queries raise explicit errors."""
        with pytest.raises(FileNotFoundError):
            parse_reference_file(tmp_path / "nonexistent.md")

        with pytest.raises(FileNotFoundError):
            scan_corpus(tmp_path / "missing_dir")

        (tmp_path / "tiny.md").write_text("# Tiny\nBody.\n", encoding="utf-8")
        snap = scan_corpus(tmp_path)

        with pytest.raises(ValueError, match="must not be empty"):
            find_section(snap, "   ")

        with pytest.raises(ValueError, match="No section matching"):
            find_section(snap, "nonexistent-chapter-xyz")

    def test_live_default_references_dir_if_populated(self) -> None:
        """If default references/*.md files exist in workspace, scan_corpus parses them cleanly."""
        if DEFAULT_REFERENCES_DIR.is_dir() and list(
            DEFAULT_REFERENCES_DIR.glob("*.md")
        ):
            snap = scan_corpus()
            assert len(snap.documents) >= 1
            assert snap.total_sections >= 5
