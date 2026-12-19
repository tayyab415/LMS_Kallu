# Actionable examples

Internal only. Each example shows the learner, what the system did and what the rule or held-out future expected.

## evals.baselines.initial+catalog

No hard failures.

### Largest NDCG@3 losses against hybrid

- loss 0.973. evals.baselines.initial+catalog: ['Introduction to conduct and ethics: refresher', 'Advanced office procedure: toolkit', 'Introduction to conduct and ethics: refresher II']; hybrid: ['Working with data handling: casebook', 'Working with conduct and ethics: refresher', 'Advanced conduct and ethics: workshop']
  - learner `u0465-qedd` cohort **returning**, dominant process **affinity**
  - enrolled: ['Introduction to data handling: workshop', 'Advanced data handling: essentials', 'Working with data handling: refresher']
  - interests: ['Conduct and ethics: case practice', 'Conduct and ethics: standard forms']
  - last attempts: Data handling: quality control practice ✓, Data handling: quality control independent ✓, Data handling: escalation independent ✓, Data handling: foundations practice ✓, Data handling: quality control practice ✗
  - last activity: watch(Foundations), pause(Foundations), watch(Quality control), speed(Quality control), pause(Quality control), help(Core workflow (part 2))
  - held-out future: ['Working with data handling: casebook', 'Advanced conduct and ethics: workshop', 'Working with conduct and ethics: refresher']
- loss 0.973. evals.baselines.initial+catalog: ['Working with data handling: refresher', 'Working with data handling: casebook', 'Introduction to conduct and ethics: refresher']; hybrid: ['Working with workplace safety: deep dive', 'Advanced workplace safety: toolkit', 'Introduction to workplace safety: toolkit']
  - learner `u0380-dbbx` cohort **contradictory**, dominant process **goal**
  - enrolled: ['Working with workplace safety: refresher']
  - interests: ['Data handling: escalation']
  - last attempts: Workplace safety: key terms practice ✓
  - last activity: watch(Key terms (part 2)), replay(Key terms (part 2)), seek(Key terms (part 2))
  - held-out future: ['Working with workplace safety: deep dive', 'Introduction to workplace safety: toolkit', 'Advanced workplace safety: toolkit']
- loss 0.895. evals.baselines.initial+catalog: ['Introduction to workplace safety: toolkit', 'Working with workplace safety: deep dive', 'Introduction to digital tools: essentials']; hybrid: ['Advanced conduct and ethics: workshop', 'Advanced digital tools: refresher II', 'Advanced digital tools: refresher']
  - learner `u0715-seax` cohort **seeker**, dominant process **progression**
  - enrolled: ['Working with procurement: refresher', 'Working with digital tools: refresher', 'Working with conduct and ethics: refresher']
  - interests: ['Written communication: core workflow', 'Workplace safety: key terms']
  - last attempts: Procurement: key terms independent ✗, Procurement: quality control practice ✗, Procurement: quality control independent ✗, Digital tools: analysis practice ✓, Digital tools: analysis independent ✗
  - last activity: seek(Standard forms), transcript(Standard forms), watch(Reading the rules), watch(Reading the rules), pause(Reading the rules), seek(Reading the rules)
  - held-out future: ['Advanced conduct and ethics: workshop', 'Advanced digital tools: refresher II', 'Introduction to conduct and ethics: refresher II']
- loss 0.895. evals.baselines.initial+catalog: ['Introduction to digital tools: essentials', 'Introduction to conduct and ethics: refresher', 'Introduction to public finance: workshop']; hybrid: ['Advanced digital tools: refresher II', 'Advanced digital tools: refresher', 'Introduction to digital tools: essentials']
  - learner `u0683-htkk` cohort **seeker**, dominant process **goal**
  - enrolled: ['Working with digital tools: refresher']
  - interests: none
  - last attempts: none
  - last activity: seek(Case practice), watch(Analysis), seek(Analysis), seek(Analysis), speed(Analysis), seek(Analysis)
  - held-out future: ['Advanced digital tools: refresher II', 'Advanced digital tools: refresher', 'Advanced public finance: essentials']
- loss 0.895. evals.baselines.initial+catalog: ['Working with citizen services: casebook', 'Introduction to citizen services: essentials', 'Working with citizen services: refresher']; hybrid: ['Working with procurement: refresher', 'Introduction to procurement: deep dive', 'Working with citizen services: casebook']
  - learner `u0597-evvf` cohort **support**, dominant process **support**
  - enrolled: ['Working with procurement: workshop']
  - interests: ['Citizen services: foundations', 'Citizen services: key terms']
  - last attempts: Procurement: foundations practice ✗, Procurement: foundations practice ✓, Procurement: reading the rules practice ✓, Procurement: case practice practice ✓, Procurement: quality control practice ✓
  - last activity: help(Case practice), watch(Quality control), watch(Quality control), seek(Quality control), transcript(Quality control), help(Quality control)
  - held-out future: ['Working with procurement: refresher', 'Introduction to procurement: deep dive', 'Advanced digital tools: refresher']

### Weakest valid plans (needed coverage)

- Working with citizen services: refresher (current, budget 900), coverage 0.00: plan []; truth-aware plan ['Handling exceptions (279s)']; warnings []
  - learner `u0215-ayrp` cohort **skip**, dominant process **progression**
  - enrolled: ['Advanced workplace safety: toolkit', 'Working with citizen services: refresher']
  - interests: none
  - last attempts: Citizen services: standard forms practice ✓, Citizen services: escalation practice ✓, Citizen services: escalation independent ✓, Citizen services: key terms practice ✗, Citizen services: key terms independent ✗
  - last activity: pause(Escalation (part 2)), seek(Escalation (part 2)), watch(Key terms), watch(Key terms), watch(Key terms), replay(Key terms)
  - held-out future: ['Working with data handling: casebook', 'Advanced public finance: essentials', 'Advanced written communication: toolkit']
- Working with citizen services: casebook (next, budget 900), coverage 0.00: plan ['Escalation (365s)', 'Standard forms (501s)']; truth-aware plan ['Key terms (281s)']; warnings []
  - learner `u0277-vawg` cohort **diagnostic**, dominant process **progression**
  - enrolled: ['Working with citizen services: refresher']
  - interests: none
  - last attempts: Citizen services: handling exceptions diagnostic ✗, Citizen services: standard forms diagnostic ✗, Workplace safety: foundations diagnostic ✓, Citizen services: foundations diagnostic ✓, Citizen services: escalation practice ✓
  - last activity: watch(Escalation (part 1)), seek(Escalation (part 1)), watch(Escalation (part 2)), watch(Escalation (part 2)), watch(Escalation (part 2)), speed(Escalation (part 2))
  - held-out future: ['Working with citizen services: casebook', 'Working with citizen services: in practice', 'Advanced digital tools: refresher II']
- Introduction to citizen services: essentials (next, budget 900), coverage 0.00: plan ['Foundations (113s)', 'Escalation (158s)']; truth-aware plan ['Standard forms (part 1) (335s)']; warnings []
  - learner `u0438-mufg` cohort **returning**, dominant process **progression**
  - enrolled: ['Advanced digital tools: refresher II', 'Introduction to conduct and ethics: refresher', 'Advanced conduct and ethics: workshop', 'Working with citizen services: casebook']
  - interests: none
  - last attempts: Citizen services: standard forms practice ✗, Citizen services: standard forms independent ✓, Citizen services: handling exceptions practice ✗, Citizen services: handling exceptions independent ✓, Citizen services: key terms practice ✓
  - last activity: pause(Standard forms), watch(Handling exceptions), watch(Handling exceptions), speed(Handling exceptions), watch(Key terms), pause(Key terms)
  - held-out future: ['Introduction to citizen services: essentials', 'Working with citizen services: in practice', 'Introduction to public finance: workshop']

## learning.recommend+catalog

No hard failures.

### Largest NDCG@3 losses against hybrid

- loss 0.973. learning.recommend+catalog: ['Introduction to public finance: workshop', 'Introduction to conduct and ethics: refresher', 'Introduction to public finance: toolkit']; hybrid: ['Working with data handling: refresher', 'Working with data handling: casebook', 'Advanced data handling: essentials']
  - learner `u0260-gfwy` cohort **diagnostic**, dominant process **affinity**
  - enrolled: ['Introduction to data handling: workshop']
  - interests: ['Data handling: core workflow']
  - last attempts: Data handling: quality control diagnostic ✓, Procurement: reading the rules diagnostic ✓, Data handling: record keeping diagnostic ✓, Data handling: foundations diagnostic ✓, Data handling: quality control independent ✓
  - last activity: speed(Foundations), watch(Quality control (part 1)), watch(Quality control (part 1)), speed(Quality control (part 1)), pause(Quality control (part 1)), explain(Quality control (part 1))
  - held-out future: ['Working with data handling: refresher', 'Advanced data handling: essentials', 'Working with data handling: casebook']
- loss 0.840. learning.recommend+catalog: ['Introduction to public finance: toolkit', 'Introduction to public finance: workshop', 'Working with data handling: refresher']; hybrid: ['Advanced public finance: essentials', 'Introduction to public finance: toolkit', 'Advanced data handling: essentials']
  - learner `u0659-grnc` cohort **seeker**, dominant process **recency**
  - enrolled: ['Working with public finance: casebook']
  - interests: ['Data handling: record keeping', 'Data handling: escalation', 'Data handling: core workflow']
  - last attempts: none
  - last activity: watch(Case practice), seek(Case practice), seek(Case practice), speed(Case practice), seek(Case practice)
  - held-out future: ['Advanced public finance: essentials', 'Advanced data handling: essentials', 'Working with workplace safety: deep dive']
- loss 0.817. learning.recommend+catalog: ['Advanced digital tools: refresher II', 'Introduction to public finance: workshop', 'Introduction to conduct and ethics: refresher']; hybrid: ['Working with workplace safety: refresher', 'Advanced workplace safety: toolkit', 'Advanced digital tools: refresher II']
  - learner `u0714-rqtx` cohort **seeker**, dominant process **support**
  - enrolled: ['Working with workplace safety: deep dive', 'Introduction to workplace safety: toolkit']
  - interests: ['Workplace safety: checks and reviews', 'Workplace safety: planning', 'Workplace safety: foundations']
  - last attempts: Workplace safety: planning practice ✓, Workplace safety: planning independent ✓, Workplace safety: analysis practice ✗
  - last activity: watch(Foundations), seek(Foundations), seek(Foundations), seek(Foundations), speed(Foundations), seek(Foundations)
  - held-out future: ['Advanced workplace safety: toolkit', 'Working with workplace safety: refresher', 'Introduction to public finance: toolkit']
- loss 0.817. learning.recommend+catalog: ['Introduction to conduct and ethics: refresher', 'Advanced office procedure: toolkit', 'Introduction to conduct and ethics: refresher II']; hybrid: ['Advanced conduct and ethics: workshop', 'Working with citizen services: refresher', 'Working with citizen services: casebook']
  - learner `u0050-azys` cohort **cold**, dominant process **popularity**
  - enrolled: none
  - interests: ['Conduct and ethics: case practice', 'Citizen services: key terms']
  - last attempts: none
  - last activity: none
  - held-out future: ['Working with citizen services: refresher', 'Working with citizen services: casebook', 'Advanced conduct and ethics: workshop']
- loss 0.763. learning.recommend+catalog: ['Working with office procedure: deep dive', 'Introduction to conduct and ethics: refresher', 'Introduction to conduct and ethics: refresher II']; hybrid: ['Advanced conduct and ethics: workshop', 'Advanced office procedure: toolkit', 'Introduction to conduct and ethics: refresher']
  - learner `u0640-brgq` cohort **seeker**, dominant process **progression**
  - enrolled: ['Working with office procedure: toolkit', 'Working with conduct and ethics: refresher']
  - interests: none
  - last attempts: none
  - last activity: seek(Standard forms), watch(Reading the rules), seek(Reading the rules), seek(Reading the rules), speed(Reading the rules), seek(Reading the rules)
  - held-out future: ['Advanced conduct and ethics: workshop', 'Working with procurement: workshop', 'Advanced office procedure: toolkit']

### Weakest valid plans (needed coverage)

- Introduction to digital tools: essentials (next, budget 900), coverage 0.00: plan ['Key terms (part 1) (292s)', 'Key terms (part 2) (601s)']; truth-aware plan ['Foundations (800s)']; warnings []
  - learner `u0099-vhaq` cohort **typical**, dominant process **support**
  - enrolled: ['Introduction to office procedure: in practice', 'Working with written communication: deep dive', 'Working with written communication: in practice']
  - interests: ['Office procedure: escalation', 'Office procedure: analysis']
  - last attempts: Written communication: key terms practice ✗, Written communication: standard forms practice ✗, Written communication: standard forms practice ✗
  - last activity: seek(Reading the rules), transcript(Reading the rules), explain(Reading the rules), watch(Key terms), seek(Key terms), watch(Standard forms)
  - held-out future: ['Introduction to digital tools: essentials', 'Working with workplace safety: deep dive', 'Advanced written communication: toolkit']
- Working with citizen services: refresher (current, budget 900), coverage 0.00: plan []; truth-aware plan ['Handling exceptions (279s)']; warnings []
  - learner `u0215-ayrp` cohort **skip**, dominant process **progression**
  - enrolled: ['Advanced workplace safety: toolkit', 'Working with citizen services: refresher']
  - interests: none
  - last attempts: Citizen services: standard forms practice ✓, Citizen services: escalation practice ✓, Citizen services: escalation independent ✓, Citizen services: key terms practice ✗, Citizen services: key terms independent ✗
  - last activity: pause(Escalation (part 2)), seek(Escalation (part 2)), watch(Key terms), watch(Key terms), watch(Key terms), replay(Key terms)
  - held-out future: ['Working with data handling: casebook', 'Advanced public finance: essentials', 'Advanced written communication: toolkit']
- Introduction to citizen services: essentials (next, budget 900), coverage 0.00: plan ['Foundations (113s)', 'Escalation (158s)']; truth-aware plan ['Standard forms (part 1) (335s)']; warnings []
  - learner `u0438-mufg` cohort **returning**, dominant process **progression**
  - enrolled: ['Advanced digital tools: refresher II', 'Introduction to conduct and ethics: refresher', 'Advanced conduct and ethics: workshop', 'Working with citizen services: casebook']
  - interests: none
  - last attempts: Citizen services: standard forms practice ✗, Citizen services: standard forms independent ✓, Citizen services: handling exceptions practice ✗, Citizen services: handling exceptions independent ✓, Citizen services: key terms practice ✓
  - last activity: pause(Standard forms), watch(Handling exceptions), watch(Handling exceptions), speed(Handling exceptions), watch(Key terms), pause(Key terms)
  - held-out future: ['Introduction to citizen services: essentials', 'Working with citizen services: in practice', 'Introduction to public finance: workshop']

