# Knowledge tracing: sources read before the benchmark (18 Dec 2026)

Internal, developer-only. These sources set the baselines, metrics and leakage controls. Abstracts were read for every item marked "abstract checked". The other items are known from secondary summaries and are marked as such.

## What the field says about which model to use

- **Gervet, Koedinger, Schneider, Mitchell (2020), "When is deep learning the best approach to knowledge tracing?"**, JEDM 12(3). https://jedm.educationaldatamining.org/index.php/JEDM/article/view/451. Across 9 datasets, logistic regression with good count features leads on moderate-size data, and deep KT leads on large data or when exact timing matters. Bayesian knowledge tracing lags. (Summary from search results; full text not re-read today.)
- **Liu et al. (2022), "pyKT"**, NeurIPS Datasets and Benchmarks. https://arxiv.org/abs/2206.11460 (abstract checked). This paper reports label leakage from wrong evaluation settings, especially on ASSISTments 2009 when one question has several skill tags. Many deep KT gains over the original DKT are small.
- **Liu et al. (2023), "simpleKT"**. https://arxiv.org/abs/2302.06881 (abstract checked). Reported DKT AUC on ASSISTments 2009 ranges from 0.721 to 0.821 across papers. The authors attribute this to the lack of a standard protocol. A Rasch-style item term is a strong ingredient.
- **Sarsa et al. (2022), "Empirical evaluation of deep learning models for knowledge tracing: of hyperparameters and metrics on performance and replicability"**, JEDM. https://jedm.educationaldatamining.org/index.php/JEDM/article/view/553. Deep models beat classical ones only some of the time and by small margins. Simple baselines sometimes win. (Summary from search results.)
- **Pavlik, Cen, Koedinger (2009), "Performance Factors Analysis"**, AIED 2009, FAIA 200:531–538. https://researchr.org/publication/PavlikCK09. PFA is logistic regression on prior success and failure counts per skill. It is the origin of our "counts" model. (Bibliographic record only.)
- **Pelánek (2016), "Applications of the Elo rating system in adaptive educational systems"**, Computers & Education. https://www.fi.muni.cz/~xpelanek/publications/CAE-elo.pdf. An online ability estimate updated after each answer, which is suitable for a small local profile. (Abstract via search.)
- **Piech et al. (2015), "Deep Knowledge Tracing"**. https://arxiv.org/abs/1506.05908. A recurrent network over the answer history. Our GRU is a small member of this family.

## Metrics

- **Pelánek (2015), "Metrics for evaluation of student models"**, JEDM 7(2). https://jedm.educationaldatamining.org/index.php/JEDM/article/view/JEDM087. Do not use MAE. Treat AUC with care because it ignores calibration. Log loss and Brier (RMSE) score the probabilities themselves. We make log loss primary.
- **"Fractional Information Gain: A Personalization Metric for Black-Box Predictive Models"**, AIME-Con 2026. https://aclanthology.org/2026.aimecon-main.12/ (abstract checked). An item-only baseline reaches AUC up to 0.72 with no learner history. The paper proposes measuring gain relative to item base rates. We report `gain_vs_item = 1 − logloss(model) / logloss(item prior)` in the same spirit. This is our own formula and may differ from the paper's.

## Recent work that shapes the caveats (2026)

- **"Recovering stranded discrimination in knowledge tracing: per-item bias correction via empirical-Bayes shrinkage"**, arXiv 2606.14123 (June 2026, abstract checked). https://arxiv.org/abs/2606.14123. The authors use temporal train → calibration → test splits. They argue that per-item bias, not temporal tracking, limits current models, and that "temporal tracking provides no benefit at current data densities". This is why item priors are a first-class baseline here and why we add a temporal check.
- **"One mastery threshold does not fit all knowledge tracing models"**, arXiv 2610.00095 (abstract checked). https://arxiv.org/abs/2610.00095. The same probability cutoff means different things for different models. Any product use of a "mastered" threshold must be set per model. This benchmark does not choose one.
- **Anonymous 2025 survey (OpenReview)**, https://openreview.net/pdf/f751f4dcf165baf56a8014b70f01084320905891.pdf. This repeats the Gervet finding. It is unreviewed and is not relied on.

## Dataset

**ASSISTments 2009–2010 skill-builder data, corrected version** (one row per student-problem; multi-skill problems collapsed into a single row with joined skill ids). Page: https://sites.google.com/site/assistmentsdata/home/2009-2010-assistment-data/skill-builder-data-2009-2010. File: Google Drive id `1NNXHFRxcArrU0ZJSb9BIL56vmUt5FhlE`. Downloaded 18 Dec 2026: 64,412,812 bytes, SHA-256 `162ef8d2d28bcbfea6591a282994062bd8d5eaa00636544292a0d268dca6e5da`.

Why this one:
- Real, anonymised maths practice from middle-school students in an online tutor. Skills are tagged, and a problem can have more than one skill (16% of original problems do). Practice repeats until three correct answers in a row.
- Immediate correctness feedback. Hints and step-by-step help are logged per problem (`hint_count`, `first_action`, `bottom_hint`), which lets us test whether prior help adds information.
- Small: 346,860 rows, 4,217 learners and 64 MB, within the 200 MB cache limit.
- The corrected file removes the duplicated multi-skill rows that pyKT identified as a leakage source.

Terms (https://sites.google.com/site/assistmentsdata/termsofuseforusingdata): this is research use of anonymised data under the WPI IRB. Users must not try to re-identify students, must not pass the data on, must acknowledge ASSISTments and must make their code public. We comply as follows. Raw records stay in the ignored `.local/knowledge/`, only aggregates and code are in the tree, and no school, class, teacher or user id is used as a feature or reported. The terms are a research agreement, not an open licence, so this data cannot ship in the product or a demo.

Citation requested by the page: Feng, M., Heffernan, N.T., & Koedinger, K.R. (2009). Addressing the assessment challenge in an Intelligent Tutoring System that tutors as it assesses. User Modeling and User-Adapted Interaction, 19, 243–266.

Rejected candidates:
- DBE-KT22 (ANU, CC-BY paper, https://arxiv.org/abs/2208.12651). The Australian Data Archive blocks scripted access and needs a login.
- EdNet and Junyi. Clearer licences (CC BY-NC variants), but the downloads run to several GB and the Mac has 3.7 GB free.
- Eedi NeurIPS 2020. Too large, and it carries demographics we do not want near the pipeline.
