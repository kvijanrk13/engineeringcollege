# Controlled Feature Generation demonstrator

This browser-local project is an educational implementation of selected ideas from manuscript SNCS-D-26-11063, "Controlled Feature Generation: False-Discovery-Rate Control for Automatically Generated Features Consumed by Gradient-Boosted Trees and Tabular Foundation Models."

## What it does

1. Reads a labeled numeric CSV in the user's browser. The dataset is not sent to the Django server by this project page.
2. Builds a bounded feature library from raw columns, squares, signed logarithms, pairwise products, pairwise sums, and ratios.
3. Applies one of two manuscript-inspired filters:
   - Route K: conditional parent-block residual resampling, symmetric statistic centering, e-value construction, and the e-value Benjamini-Hochberg (e-BH) rule.
   - Route D: cross-fitted ridge nuisance predictions, partial-association statistics in two halves, a mirror statistic, and a mirror threshold.
4. Displays selected candidates, their formulas, parent columns, the run split, nominal q, and a downloadable JSON summary.

## Modules

- `controlled_feature_generation/csv.mjs`: strict CSV parsing and selection of target/input columns.
- `controlled_feature_generation/features.mjs`: standardized candidate definitions and parent lineage.
- `controlled_feature_generation/math.mjs`: seeded shuffling, ridge predictions, median absolute deviation, and standardized partial statistics.
- `controlled_feature_generation/route_k.mjs`: approximate conditional randomization and e-BH.
- `controlled_feature_generation/route_d.mjs`: cross-fitted partial statistics and mirror filtering.
- `controlled_feature_generation/app.mjs`: browser interface and report export.
- `../Test Cases/sample_training.csv`: reproducible synthetic education-style example.

## Methods and formulas

For candidate `f_j` with parent set `P_j`, the manuscript's derived-feature null is

`H_j: f_j is conditionally independent of Y given X_{-P_j}`.

Route K uses a statistic of the form

`T_j^(b) = n^-1 sum_i (Y_i - g_hat_P(X_{-P_j,i})) (f_j(X_P,i^(b)) - m_bar_j,i)`,

where `b=0` is the observed parent block and `b=1,...,M` are conditional resamples; `m_bar` is the symmetric row-wise mean across the observed and resampled feature values. The e-value uses

`e_j = (M+1) h(T_j^(0)) / sum_{b=0}^M h(T_j^(b))`,

with `h(t)=exp(lambda*abs(t)/s_hat_j)`, `s_hat_j` based on the median absolute deviation, and the manuscript's e-BH threshold `e_(k) >= m/(q*k)`.

Route D computes partial statistics `T_j^(1)` and `T_j^(2)` on two halves, then

`M_j = sign(T_j^(1) T_j^(2)) (abs(T_j^(1)) + abs(T_j^(2)))`.

It selects positive mirrors above a threshold where

`(1 + #{M_j <= -t}) / max(1, #{M_j >= t}) <= q`.

## Important interpretation limits

- Route K's manuscript theorem assumes an exact conditional sampler. This browser version fits linear conditional means and resamples fitted residuals, so the sampler is approximate and the finite-sample theorem does not apply to a run.
- Route D in the manuscript has asymptotic FDR control under nuisance-rate, moment, growth, and parent-overlap conditions. This browser version uses simple ridge nuisance regressions and does not verify those conditions; report its selections as exploratory.
- The feature library is a small educational subset, not the manuscript's full generator and not its benchmark configuration. It does not implement a boosted-tree consumer, the paper's full nonlinear transformed statistic, multiple data splitting, or the manuscript's separate inner-sample redundancy test.
- One real dataset does not provide the ground-truth null labels needed to calculate empirical FDR. The UI reports the nominal q and selected candidates, not an observed FDR estimate.
- Federation, full provenance tracking, and differential privacy in Objective 1 are not implemented here. In-browser processing is not a differential-privacy guarantee.
- This software is not a causal analysis or a basis for automated high-impact decisions.

## Run in the website

Open **FEDERATED ENGINEERING AND FEDERATED LEARNING**, then **Controlled Feature Generation**. Choose a CSV, target column, 2-6 numeric inputs, Route K or Route D, and nominal q. Route K also accepts 20-200 conditional resamples. The file limit is 1 MB and 5,000 rows. Run the analysis and optionally download the JSON report.

The project page displays all 22 CSE review slides in a browser-native image viewer with Previous/Next controls and fullscreen. It also provides the original PPTX and a PDF preview as downloads or separate tabs.

The page includes a generated example dataset and instructions. All feature selection runs in the browser without a network request.

## Source and manuscript

The project is an independently written teaching demonstrator and does not reproduce the manuscript's code or claim to reproduce its numerical results. It illustrates the method definitions and formulas while exposing the assumptions that are not met by this simplified implementation.
