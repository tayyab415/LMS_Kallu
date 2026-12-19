# Actionable examples

Internal only. Each example shows the learner, what the system did and what the rule or held-out future expected.

## evals.baselines.initial+catalog

No hard failures.

### Largest NDCG@3 losses against hybrid

- loss 1.000. evals.baselines.initial+catalog: ['Working with conduct and ethics: toolkit', 'Working with conduct and ethics: casebook', 'Working with citizen services: toolkit']; hybrid: ['Working with public finance: essentials', 'Working with public finance: refresher', 'Working with conduct and ethics: workshop']
  - learner `u0306-nffu` cohort **returning**, dominant process **affinity**
  - enrolled: ['Advanced written communication: refresher', 'Introduction to written communication: in practice', 'Advanced written communication: essentials', 'Working with written communication: in practice', 'Introduction to public finance: casebook']
  - interests: ['Written communication: reading the rules', 'Written communication: core workflow', 'Conduct and ethics: handling exceptions']
  - last attempts: Written communication: foundations practice ✓, Public finance: foundations practice ✗, Written communication: escalation practice ✓, Written communication: escalation independent ✓, Public finance: reading the rules independent ✗
  - last activity: explain(Escalation (part 2)), watch(Reading the rules), watch(Reading the rules), watch(Reading the rules), pause(Reading the rules), explain(Reading the rules)
  - held-out future: ['Working with public finance: essentials', 'Working with public finance: refresher', 'Working with conduct and ethics: workshop']
- loss 1.000. evals.baselines.initial+catalog: ['Introduction to public finance: casebook', 'Introduction to written communication: in practice', 'Working with digital tools: in practice']; hybrid: ['Advanced office procedure: essentials', 'Working with workplace safety: in practice', 'Advanced office procedure: deep dive']
  - learner `u0190-vjdm` cohort **diagnostic**, dominant process **affinity**
  - enrolled: ['Introduction to office procedure: casebook']
  - interests: ['Digital tools: key terms']
  - last attempts: Workplace safety: quality control diagnostic ✗, Workplace safety: handling exceptions diagnostic ✗, Office procedure: foundations diagnostic ✗, Office procedure: case practice diagnostic ✗, Office procedure: key terms diagnostic ✗
  - last activity: watch(Foundations), seek(Foundations)
  - held-out future: ['Advanced office procedure: essentials', 'Working with workplace safety: in practice', 'Advanced office procedure: deep dive']
- loss 1.000. evals.baselines.initial+catalog: ['Working with citizen services: toolkit', 'Working with digital tools: in practice', 'Introduction to public finance: casebook']; hybrid: ['Working with written communication: in practice', 'Introduction to written communication: in practice', 'Working with workplace safety: in practice']
  - learner `u0091-bpny` cohort **typical**, dominant process **progression**
  - enrolled: ['Introduction to workplace safety: in practice II', 'Advanced written communication: refresher', 'Advanced written communication: essentials']
  - interests: none
  - last attempts: Written communication: foundations practice ✓, Written communication: escalation independent ✗, Written communication: core workflow practice ✓, Written communication: reading the rules practice ✗, Written communication: key terms practice ✗
  - last activity: watch(Key terms (part 2)), watch(Key terms (part 2)), seek(Key terms (part 2)), watch(Analysis), watch(Analysis), pause(Analysis)
  - held-out future: ['Working with written communication: in practice', 'Introduction to written communication: in practice', 'Working with workplace safety: in practice']
- loss 0.922. evals.baselines.initial+catalog: ['Working with digital tools: in practice', 'Introduction to citizen services: refresher', 'Introduction to procurement: in practice']; hybrid: ['Advanced written communication: refresher', 'Working with written communication: in practice', 'Advanced written communication: essentials']
  - learner `u0357-hazb` cohort **returning**, dominant process **recency**
  - enrolled: ['Working with public finance: essentials', 'Working with public finance: refresher', 'Introduction to public finance: casebook', 'Introduction to written communication: in practice']
  - interests: ['Public finance: handling exceptions']
  - last attempts: Public finance: handling exceptions independent ✗, Public finance: quality control practice ✗, Public finance: reading the rules independent ✓, Public finance: foundations independent ✗, Written communication: escalation practice ✓
  - last activity: watch(Reading the rules), speed(Reading the rules), watch(Foundations), speed(Foundations), pause(Foundations), help(Foundations)
  - held-out future: ['Working with written communication: in practice', 'Advanced written communication: refresher', 'Advanced written communication: essentials']
- loss 0.895. evals.baselines.initial+catalog: ['Working with procurement: deep dive', 'Introduction to citizen services: refresher', 'Introduction to procurement: in practice']; hybrid: ['Working with digital tools: in practice', 'Introduction to workplace safety: in practice', 'Working with public finance: refresher']
  - learner `u0486-euha` cohort **seeker**, dominant process **support**
  - enrolled: ['Working with conduct and ethics: toolkit', 'Working with digital tools: deep dive', 'Introduction to digital tools: refresher']
  - interests: ['Procurement: quality control']
  - last attempts: Digital tools: escalation independent ✗, Digital tools: analysis practice ✓, Digital tools: analysis independent ✗
  - last activity: watch(Foundations), seek(Foundations), seek(Foundations), seek(Foundations), speed(Foundations), seek(Foundations)
  - held-out future: ['Working with digital tools: in practice', 'Introduction to workplace safety: in practice', 'Introduction to workplace safety: in practice II']

### Weakest valid plans (needed coverage)

- Introduction to workplace safety: in practice II (next, budget 900), coverage 0.00: plan ['Foundations (286s)']; truth-aware plan ['Reporting (691s)']; warnings []
  - learner `u0092-gsgj` cohort **typical**, dominant process **recency**
  - enrolled: ['Introduction to workplace safety: in practice', 'Working with workplace safety: essentials']
  - interests: ['Procurement: standard forms', 'Office procedure: key terms', 'Procurement: reading the rules']
  - last attempts: Digital tools: analysis practice ✓, Workplace safety: reporting independent ✗, Procurement: reading the rules practice ✓
  - last activity: watch(Reading the rules), pause(Reading the rules), replay(Reading the rules), seek(Reading the rules), watch(Handling exceptions), watch(Handling exceptions)
  - held-out future: ['Introduction to workplace safety: in practice II', 'Working with workplace safety: in practice', 'Advanced written communication: essentials']
- Introduction to procurement: refresher (current, budget 1800), coverage 0.00: plan ['Foundations (554s)', 'Case practice (378s)']; truth-aware plan ['Reading the rules (1330s)']; warnings []
  - learner `u0111-kxdr` cohort **typical**, dominant process **affinity**
  - enrolled: ['Working with procurement: deep dive', 'Working with procurement: toolkit', 'Introduction to procurement: refresher']
  - interests: ['Procurement: planning']
  - last attempts: Procurement: handling exceptions practice ✗, Procurement: quality control practice ✗, Procurement: reporting practice ✗, Procurement: handling exceptions practice ✗, Procurement: foundations practice ✓
  - last activity: watch(Reporting), pause(Reporting), watch(Foundations), watch(Foundations), watch(Foundations), pause(Foundations)
  - held-out future: ['Introduction to procurement: in practice', 'Working with workplace safety: essentials', 'Introduction to citizen services: refresher']
- Working with public finance: essentials (current, budget 1800), coverage 0.00: plan ['Foundations (763s)', 'Reading the rules (645s)', 'Handling exceptions (106s)']; truth-aware plan ['Quality control (673s)']; warnings []
  - learner `u0117-tssf` cohort **typical**, dominant process **progression**
  - enrolled: ['Working with written communication: in practice', 'Working with public finance: refresher', 'Working with public finance: essentials']
  - interests: ['Public finance: reading the rules', 'Public finance: quality control']
  - last attempts: Written communication: core workflow independent ✗, Written communication: analysis practice ✗, Written communication: analysis independent ✗, Written communication: reading the rules independent ✗
  - last activity: explain(Handling exceptions), help(Handling exceptions), watch(Foundations), watch(Foundations), watch(Foundations), pause(Foundations)
  - held-out future: ['Advanced written communication: essentials', 'Working with procurement: toolkit', 'Working with conduct and ethics: workshop']

## evals.baselines.goal+catalog

No hard failures.

### Largest NDCG@3 losses against hybrid

- loss 0.840. evals.baselines.goal+catalog: ['Working with citizen services: toolkit', 'Introduction to citizen services: refresher', 'Introduction to procurement: in practice']; hybrid: ['Working with citizen services: workshop', 'Working with citizen services: toolkit', 'Introduction to written communication: in practice']
  - learner `u0037-hnqq` cohort **cold**, dominant process **progression**
  - enrolled: none
  - interests: ['Citizen services: escalation', 'Citizen services: key terms']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with citizen services: workshop', 'Introduction to written communication: in practice', 'Working with workplace safety: in practice']
- loss 0.817. evals.baselines.goal+catalog: ['Working with procurement: deep dive', 'Introduction to procurement: in practice', 'Introduction to procurement: refresher']; hybrid: ['Working with public finance: refresher', 'Working with public finance: essentials', 'Introduction to procurement: refresher']
  - learner `u0002-mguy` cohort **cold**, dominant process **goal**
  - enrolled: none
  - interests: ['Public finance: handling exceptions', 'Public finance: analysis', 'Procurement: reading the rules']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with public finance: essentials', 'Working with public finance: refresher', 'Working with written communication: in practice']
- loss 0.763. evals.baselines.goal+catalog: ['Introduction to citizen services: refresher', 'Introduction to procurement: in practice', 'Working with citizen services: toolkit']; hybrid: ['Introduction to office procedure: casebook', 'Working with workplace safety: in practice', 'Introduction to written communication: in practice']
  - learner `u0084-phwu` cohort **typical**, dominant process **affinity**
  - enrolled: ['Advanced office procedure: essentials', 'Advanced office procedure: deep dive']
  - interests: none
  - last attempts: Office procedure: key terms independent ✓, Office procedure: case practice practice ✗, Office procedure: analysis independent ✓, Office procedure: reporting practice ✓, Office procedure: handling exceptions practice ✓
  - last activity: pause(Reporting), watch(Handling exceptions), watch(Handling exceptions), watch(Handling exceptions), speed(Handling exceptions), seek(Handling exceptions)
  - held-out future: ['Introduction to office procedure: casebook', 'Working with procurement: deep dive', 'Working with workplace safety: in practice']
- loss 0.630. evals.baselines.goal+catalog: ['Introduction to citizen services: refresher', 'Working with citizen services: toolkit', 'Working with citizen services: workshop']; hybrid: ['Working with workplace safety: essentials', 'Introduction to written communication: in practice', 'Working with written communication: in practice']
  - learner `u0311-duwb` cohort **returning**, dominant process **recency**
  - enrolled: ['Introduction to procurement: in practice', 'Introduction to procurement: refresher', 'Working with procurement: toolkit', 'Working with procurement: deep dive']
  - interests: none
  - last attempts: Procurement: reading the rules independent ✓, Procurement: case practice practice ✓, Procurement: case practice practice ✓, Procurement: case practice independent ✓, Procurement: standard forms practice ✓
  - last activity: watch(Case practice (part 2)), watch(Case practice (part 2)), watch(Standard forms), watch(Standard forms), speed(Standard forms), explain(Standard forms)
  - held-out future: ['Working with workplace safety: essentials', 'Working with public finance: essentials', 'Introduction to conduct and ethics: in practice']
- loss 0.630. evals.baselines.goal+catalog: ['Working with digital tools: in practice', 'Introduction to digital tools: refresher', 'Introduction to public finance: casebook']; hybrid: ['Working with digital tools: deep dive', 'Introduction to digital tools: refresher', 'Working with digital tools: in practice']
  - learner `u0053-rtmp` cohort **cold**, dominant process **popularity**
  - enrolled: none
  - interests: ['Digital tools: escalation', 'Digital tools: standard forms']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with digital tools: deep dive', 'Introduction to written communication: in practice', 'Introduction to office procedure: casebook']

### Weakest valid plans (needed coverage)

- Working with public finance: essentials (current, budget 1800), coverage 0.00: plan ['Foundations (763s)', 'Reading the rules (645s)', 'Handling exceptions (106s)']; truth-aware plan ['Quality control (673s)']; warnings []
  - learner `u0117-tssf` cohort **typical**, dominant process **progression**
  - enrolled: ['Working with written communication: in practice', 'Working with public finance: refresher', 'Working with public finance: essentials']
  - interests: ['Public finance: reading the rules', 'Public finance: quality control']
  - last attempts: Written communication: core workflow independent ✗, Written communication: analysis practice ✗, Written communication: analysis independent ✗, Written communication: reading the rules independent ✗
  - last activity: explain(Handling exceptions), help(Handling exceptions), watch(Foundations), watch(Foundations), watch(Foundations), pause(Foundations)
  - held-out future: ['Advanced written communication: essentials', 'Working with procurement: toolkit', 'Working with conduct and ethics: workshop']
- Advanced office procedure: deep dive (next, budget 900), coverage 0.00: plan ['Reading the rules (part 1) (250s)', 'Reading the rules (part 2) (226s)']; truth-aware plan ['Analysis (451s)']; warnings []
  - learner `u0136-szzg` cohort **skip**, dominant process **progression**
  - enrolled: ['Advanced written communication: refresher']
  - interests: ['Office procedure: analysis']
  - last attempts: Citizen services: core workflow diagnostic ✓, Office procedure: case practice diagnostic ✓, Office procedure: foundations diagnostic ✓, Written communication: foundations practice ✓, Written communication: foundations independent ✓
  - last activity: watch(Foundations), explain(Foundations)
  - held-out future: ['Advanced office procedure: deep dive', 'Working with digital tools: deep dive', 'Advanced written communication: essentials']
- Advanced office procedure: essentials (next, budget 900), coverage 0.00: plan ['Foundations (369s)', 'Reading the rules (477s)']; truth-aware plan ['Reporting (797s)']; warnings []
  - learner `u0178-ugec` cohort **skip**, dominant process **affinity**
  - enrolled: ['Advanced office procedure: deep dive']
  - interests: none
  - last attempts: Office procedure: standard forms practice ✓, Office procedure: standard forms independent ✓, Office procedure: reading the rules practice ✗, Office procedure: reading the rules practice ✗, Office procedure: reporting practice ✓
  - last activity: pause(Analysis), seek(Analysis), watch(Reporting), watch(Reporting), watch(Reporting), replay(Reporting)
  - held-out future: ['Advanced office procedure: essentials', 'Advanced written communication: refresher', 'Introduction to office procedure: casebook']

## learning.recommend+catalog

No hard failures.

### Largest NDCG@3 losses against hybrid

- loss 0.840. learning.recommend+catalog: ['Working with citizen services: toolkit', 'Introduction to citizen services: refresher', 'Introduction to public finance: casebook']; hybrid: ['Working with citizen services: workshop', 'Working with citizen services: toolkit', 'Introduction to written communication: in practice']
  - learner `u0037-hnqq` cohort **cold**, dominant process **progression**
  - enrolled: none
  - interests: ['Citizen services: escalation', 'Citizen services: key terms']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with citizen services: workshop', 'Introduction to written communication: in practice', 'Working with workplace safety: in practice']
- loss 0.763. learning.recommend+catalog: ['Introduction to citizen services: refresher', 'Introduction to procurement: in practice', 'Working with citizen services: toolkit']; hybrid: ['Introduction to office procedure: casebook', 'Working with workplace safety: in practice', 'Introduction to written communication: in practice']
  - learner `u0084-phwu` cohort **typical**, dominant process **affinity**
  - enrolled: ['Advanced office procedure: essentials', 'Advanced office procedure: deep dive']
  - interests: none
  - last attempts: Office procedure: key terms independent ✓, Office procedure: case practice practice ✗, Office procedure: analysis independent ✓, Office procedure: reporting practice ✓, Office procedure: handling exceptions practice ✓
  - last activity: pause(Reporting), watch(Handling exceptions), watch(Handling exceptions), watch(Handling exceptions), speed(Handling exceptions), seek(Handling exceptions)
  - held-out future: ['Introduction to office procedure: casebook', 'Working with procurement: deep dive', 'Working with workplace safety: in practice']
- loss 0.630. learning.recommend+catalog: ['Introduction to citizen services: refresher', 'Working with citizen services: toolkit', 'Working with citizen services: workshop']; hybrid: ['Working with workplace safety: essentials', 'Introduction to written communication: in practice', 'Working with written communication: in practice']
  - learner `u0311-duwb` cohort **returning**, dominant process **recency**
  - enrolled: ['Introduction to procurement: in practice', 'Introduction to procurement: refresher', 'Working with procurement: toolkit', 'Working with procurement: deep dive']
  - interests: none
  - last attempts: Procurement: reading the rules independent ✓, Procurement: case practice practice ✓, Procurement: case practice practice ✓, Procurement: case practice independent ✓, Procurement: standard forms practice ✓
  - last activity: watch(Case practice (part 2)), watch(Case practice (part 2)), watch(Standard forms), watch(Standard forms), speed(Standard forms), explain(Standard forms)
  - held-out future: ['Working with workplace safety: essentials', 'Working with public finance: essentials', 'Introduction to conduct and ethics: in practice']
- loss 0.630. learning.recommend+catalog: ['Introduction to digital tools: refresher', 'Working with digital tools: in practice', 'Introduction to public finance: casebook']; hybrid: ['Working with digital tools: deep dive', 'Introduction to digital tools: refresher', 'Working with digital tools: in practice']
  - learner `u0053-rtmp` cohort **cold**, dominant process **popularity**
  - enrolled: none
  - interests: ['Digital tools: escalation', 'Digital tools: standard forms']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with digital tools: deep dive', 'Introduction to written communication: in practice', 'Introduction to office procedure: casebook']
- loss 0.630. learning.recommend+catalog: ['Introduction to citizen services: refresher', 'Introduction to public finance: casebook', 'Working with procurement: deep dive']; hybrid: ['Introduction to written communication: in practice', 'Working with conduct and ethics: workshop', 'Working with public finance: refresher']
  - learner `u0033-ebsz` cohort **cold**, dominant process **popularity**
  - enrolled: none
  - interests: none
  - last attempts: none
  - last activity: none
  - held-out future: ['Introduction to written communication: in practice', 'Working with procurement: toolkit', 'Advanced written communication: refresher']

### Weakest valid plans (needed coverage)

- Working with public finance: essentials (current, budget 1800), coverage 0.00: plan ['Foundations (763s)', 'Reading the rules (645s)', 'Handling exceptions (106s)']; truth-aware plan ['Quality control (673s)']; warnings []
  - learner `u0117-tssf` cohort **typical**, dominant process **progression**
  - enrolled: ['Working with written communication: in practice', 'Working with public finance: refresher', 'Working with public finance: essentials']
  - interests: ['Public finance: reading the rules', 'Public finance: quality control']
  - last attempts: Written communication: core workflow independent ✗, Written communication: analysis practice ✗, Written communication: analysis independent ✗, Written communication: reading the rules independent ✗
  - last activity: explain(Handling exceptions), help(Handling exceptions), watch(Foundations), watch(Foundations), watch(Foundations), pause(Foundations)
  - held-out future: ['Advanced written communication: essentials', 'Working with procurement: toolkit', 'Working with conduct and ethics: workshop']
- Advanced office procedure: deep dive (next, budget 900), coverage 0.00: plan ['Reading the rules (part 1) (250s)', 'Reading the rules (part 2) (226s)']; truth-aware plan ['Analysis (451s)']; warnings []
  - learner `u0136-szzg` cohort **skip**, dominant process **progression**
  - enrolled: ['Advanced written communication: refresher']
  - interests: ['Office procedure: analysis']
  - last attempts: Citizen services: core workflow diagnostic ✓, Office procedure: case practice diagnostic ✓, Office procedure: foundations diagnostic ✓, Written communication: foundations practice ✓, Written communication: foundations independent ✓
  - last activity: watch(Foundations), explain(Foundations)
  - held-out future: ['Advanced office procedure: deep dive', 'Working with digital tools: deep dive', 'Advanced written communication: essentials']
- Advanced office procedure: essentials (next, budget 900), coverage 0.00: plan ['Foundations (369s)', 'Reading the rules (477s)']; truth-aware plan ['Reporting (797s)']; warnings []
  - learner `u0178-ugec` cohort **skip**, dominant process **affinity**
  - enrolled: ['Advanced office procedure: deep dive']
  - interests: none
  - last attempts: Office procedure: standard forms practice ✓, Office procedure: standard forms independent ✓, Office procedure: reading the rules practice ✗, Office procedure: reading the rules practice ✗, Office procedure: reporting practice ✓
  - last activity: pause(Analysis), seek(Analysis), watch(Reporting), watch(Reporting), watch(Reporting), replay(Reporting)
  - held-out future: ['Advanced office procedure: essentials', 'Advanced written communication: refresher', 'Introduction to office procedure: casebook']

