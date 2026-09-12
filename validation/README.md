# Validation data

`cases.json` is a manifest for repositories that have already been cloned locally.
The Stage 10 runner never downloads repositories. Add a case only when its commit
pair and test target are reproducible and record `expected_transition` as
`inconclusive` when no independent evidence exists.