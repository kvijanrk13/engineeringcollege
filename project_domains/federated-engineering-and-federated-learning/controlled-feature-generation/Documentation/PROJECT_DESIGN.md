# Project design and Objective 1 relationship

## Research problem

Expand-and-reduce automated feature engineering creates many candidate columns and retains candidates that score well. Adaptive search can select noise. For a generated feature, the ordinary conditional-independence null given every raw input is degenerate because the feature is a deterministic function of its parent inputs.

## Manuscript's method

The manuscript defines a derived-feature null relative to the candidate's non-parent raw columns. It proposes two filters:

- Route K: model-X conditional randomization. Under an exact conditional sampler, an exchangeability argument yields e-values, aggregated with e-BH for finite-sample FDR control.
- Route D: data-splitting mirror statistics with cross-fitted nuisance regressions. It avoids a feature-law assumption and provides asymptotic FDR control under stated rate, moment, and parent-overlap conditions.

The manuscript separates predictive redundancy relative to parents from its primary FDR definition and applies a separate inner-sample paired test for redundancy.

## Demonstrator pipeline

1. Parse a labeled numeric CSV in browser memory.
2. Split rows using the selected route's paper-inspired proportions.
3. Fit standardization parameters on the generation partition.
4. Build a small fixed set of raw, squared, signed-log, product, sum, and ratio candidates.
5. Compute Route K e-values or Route D mirror statistics.
6. Apply the selected threshold and display parent columns, formulas, statistics, selected candidates, q, and run limitations.

## What remains to achieve Objective 1

Objective 1 calls for a federated feature-generation framework with provenance tracking, FDR control, and differential privacy. This demonstrator only illustrates feature generation and the central mechanics of Routes K and D. A full objective would still need:

- A specified federation model and cross-site aggregation protocol.
- A feature-provenance record for program, parent columns, source site, code/data versions, and selection decision.
- A differential-privacy definition, threat model, privacy budget, and mechanisms.
- A new proof and evaluation for the combined global FDR guarantee under heterogeneous sites and privacy noise.

The browser-local upload means only that the CSV is not transmitted by the page. It is not differential privacy. The approximate sampler and nuisance fits also mean this prototype does not claim the manuscript's theorem guarantees.
