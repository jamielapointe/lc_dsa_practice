---
name: optimization-loop
description: >-
  Orchestrates an agentic hypothesis-driven optimization loop for C++23 systems components using Google Benchmark and Bayesian (BEST + ROPE) performance
  analysis, featuring Preloop stabilization, Fast-Screen and full-statistical benchmark gates, automated git clean/commit rollbacks, pre-commit enforcement,
  and Post-Loop Academic Scribe reporting. Do NOT use for scaffolding new LeetCode or systems problems from scratch (use leetcode-setup or systems-setup),
  non-performance-critical logic without a Google Benchmark suite, or environments without the Pixi toolchain and CMake release presets.
---

# Agentic Optimization Loop Skill (C++23 Systems & Bayesian BEST)

## Related Skills

- **cpp-pro**: Modern C++23 (LLVM/Clang pinned in `pixi.toml`), low-level micro-optimizations, SIMD intrinsics (NEON, AVX2/512), cache alignment, compiler
  optimization flags.
- **cmake-pro**: Target-based CMake, Presets (`dev-release`, `benchmark`, `ci-debug`), `FILE_SET` (`HEADERS`/`SOURCES`), Ninja build configuration, IPO/LTO.
- **python-pro**: Modern Python scientific stack (`NumPy`, `SciPy`, `Polars`, `PyMC`, `nutpie`, `arviz-stats`, `Plotly`, `Marimo`, `Cyclopts`, `Structlog`)
  driving Bayesian BEST + ROPE statistical analysis, HTML reports, and reactive notebook exploration.

## Use this skill when

- The user asks to "optimize", "tune", or "accelerate" a C++23 systems component (e.g., `systems::flip_bitmap_unaligned_optimized`).
- Conducting empirical performance experiments comparing a candidate implementation against an established baseline.
- Seeking high-confidence statistical verification ($P(\text{better}) \ge 0.95$ via Bayesian BEST with ROPE) before promoting a candidate baseline.
- Running an autonomous loop that formulates hypotheses, benchmarks, validates correctness via unit tests, commits atomically, and produces Academic Scribe
  empirical reports.

## Do not use this skill when

- Scaffolding new LeetCode or systems problems from scratch (use `leetcode-setup` or `systems-setup`).
- Implementing non-performance-critical logic without a Google Benchmark suite.
- Working in an environment without the Pixi toolchain or CMake release presets.

---

## Reference Guides

- [Bayesian BEST + ROPE Mathematical Foundations](references/bayesian_best.md): Student-$t$ model, ROPE thresholding, HDI intervals, and decision matrices.
- [Hardware Tuning & Variance Mitigation Guide](references/hardware_tuning.md): CPU frequency governance, core isolation (`isolcpus`), QoS policies, seeding.
- [Subagent Coordination Protocols](references/subagent_coordination.md): Lead Optimizer and Academic Scribe hierarchy and file-first handoff message schema.
- [Academic Scribe Agent Guidelines](references/scribe_guidelines.md): Publication-grade empirical report structure, prose conventions, and LaTeX templates.

---

## Input Parameters

| Parameter | Default | Description |
| :--- | :--- | :--- |
| `target_component` | `systems::flip_bitmap_unaligned_optimized` | Fully qualified C++ function or class to optimize |
| `source_file` | `src/cpp/systems/bitmap_flip.cpp` | Path to implementation source file |
| `header_file` | `src/include/systems/bitmap_flip.hpp` | Path to public header file |
| `benchmark_target` | `bitmap_flip_benchmark` | CMake executable target name |
| `benchmark_filter` | `BM_FlipBitmap_.*` | Google Benchmark regex filter |
| `rope_threshold` | `0.02` (2.0%) | Region of Practical Equivalence for Bayesian BEST |
| `fast_screen_reps` | `3` | Iteration count for Stage-1 Fast-Screen filtering |
| `full_benchmark_reps` | `30` | Iteration count for Stage-2 full-statistical evaluation |
| `confidence_threshold` | `0.95` (95.0%) | Minimum posterior probability $P(\text{better})$ required for baseline promotion |
| `seed` | `0x5EED` | Deterministic random seed for benchmark input generation |

---

## Phase 0: Preloop Protocol

1. **Host Environment Stabilization**: Verify low background load (`ps`, `top` on macOS; performance governor / `isolcpus` on Linux per
   [references/hardware_tuning.md](references/hardware_tuning.md)) and fix deterministic seed `0x5EED`.

2. **Execute Initial Baseline Run (30 Repetitions)**:

   ```bash
   pixi run python scripts/benchmarks/run_benchmark.py \
     --experiment flip_bitmap_unaligned \
     --mode full-statistical \
     --repetitions 30 \
     --filter "BM_FlipBitmap_.*" \
     --rope 0.02
   ```

   Confirm `data/baseline/flip_bitmap_unaligned/{benchmark_raw,telemetry}.json` exist (`data/` is gitignored and must NEVER be committed).

3. **Formulate Hypothesis Backlog**: Rank 3–5 mechanical hypotheses (SIMD vectorization, 64-bit word chunking, lookup tables, branchless bit ops, cache
   alignment) specifying target code region and expected microarchitectural effect.

---

## Phase 1: Iterative Optimization Loop

For each hypothesis in the queue:

1. **Clean Git Check & Base Hash**: Verify `git status --porcelain` is empty (stop immediately if dirty), then capture `BASE_HASH=$(git rev-parse HEAD)`.

2. **Implement & Static-Check Candidate**: Edit the target C++23 implementation portably, then enforce formatting, lint, traceability, and pre-commit gates
   before benchmarking:

   ```bash
   pixi run format-cpp && pixi run lint && pixi run format-cmake-check && pixi run check-traceability && pixi run pre-commit
   ```

3. **Stage-1 Fast-Screen Benchmark (`3` Repetitions)**:

   ```bash
   pixi run python scripts/benchmarks/run_benchmark.py \
     --experiment flip_bitmap_unaligned \
     --mode fast-screen \
     --repetitions 3 \
     --filter "BM_FlipBitmap_.*" \
     --rope 0.02
   ```

   If $T_{\text{screen}} > 1.05 \times T_{\text{base}}$ (`> 5%` regression), log the regression in `data/latest/<experiment>/analysis.json`, revert cleanly via
   `git checkout -- . && git clean -fd`, and advance to the next hypothesis.

4. **Stage-2 Full BEST Benchmark (`30` Repetitions)**:

   ```bash
   pixi run python scripts/benchmarks/run_benchmark.py \
     --experiment flip_bitmap_unaligned \
     --mode full-statistical \
     --repetitions 30 \
     --filter "BM_FlipBitmap_.*" \
     --rope 0.02
   ```

   Extract $P(\text{better}) = P(\Delta\mu < -\text{ROPE})$, $P(\text{same})$, $P(\text{worse})$, 95% HDI of
   $\Delta\mu = \mu_{\text{cand}} - \mu_{\text{base}}$, and standardized effect size $\delta$ (see [references/bayesian_best.md](references/bayesian_best.md)).

5. **Evaluate & Act**:
   - **Promote ($P(\text{better}) \ge 0.95$ and $\Delta\mu < 0$)**:
     1. Run `pixi run test-cpp && pixi run check-traceability`. Never weaken or skip failing unit tests; if correctness fails and cannot be fixed without losing
        the speedup, revert to `BASE_HASH`.

     2. Stage **only** source/header/spec files (never `data/`), commit atomically (`perf(systems): optimize <target> (<hypothesis_slug>)` recording speedup,
        $P(\text{better})$, ROPE, 95% HDI, and test status), and promote the baseline:

        ```bash
        pixi run python scripts/benchmarks/run_benchmark.py --experiment flip_bitmap_unaligned --promote
        ```

     3. Update `BASE_HASH=$(git rev-parse HEAD)`.
   - **Reject ($P(\text{better}) < 0.95$ or regressed)**: Log metrics in `data/latest/<experiment>/analysis.json`, revert via
     `git checkout -- . && git clean -fd`, and confirm `git status --porcelain` is empty.

---

## Phase 2: Post-Loop Protocol & Subagent Reporting

1. **Interactive Report & Marimo Explorer**:
   - Share clickable report path `data/latest/<experiment>/report.html` and Marimo explorer command
     `pixi run marimo edit notebooks/benchmark_telemetry_explorer.py` (validated via `pixi run notebook-check`).
   - Summarize all tested hypotheses, speedups, and posterior probabilities in a Markdown table, flagging any regime crossover anomalies (e.g. `< 64`-bit vs.
     `> 1024`-bit inputs).
2. **Workspace Hygiene**: Verify `data/` remains untracked/gitignored and `git status --porcelain` is clean.
3. **Academic Scribe Handoff**: Delegate formal empirical report synthesis (`data/latest/<experiment>/ACADEMIC_REPORT.md`) to `academic_scribe` using the
   file-first handoff protocol in [references/subagent_coordination.md](references/subagent_coordination.md) and section structure in
   [references/scribe_guidelines.md](references/scribe_guidelines.md).
