# Stage 9 robustness fixtures

Stage 9 uses small temporary Git repositories in the test suite to validate the
existing pipeline across concurrency, synchronization, timing, randomness,
shared mutable state, ordering, combined signals, stable-to-flaky execution,
negative controls, multiple files, and added files.

The fixtures are generated locally by `tests/test_stage9_robustness.py`, so no
external repositories or services are required. They are validation examples,
not claims of universal flaky-test detection or confirmed root causes.