# Evidence-Traced Threat Model Demonstration

This packet turns the public benchmark into a five-minute screen recording or
live demonstration. It uses checked-in synthetic data and contains no Amazon or
customer information.

## What the audience sees

1. A 12-line service description with three planted risks.
2. A baseline response with no resolvable source citations.
3. A skill-assisted response that identifies all three risks and cites the
   exact lines.
4. The deterministic score files behind the 1.0/5 and 5.0/5 averages.

## Run the local walkthrough

From the repository root:

```bash
python3 demos/evidence-traced-threat-model/run_demo.py
```

The command reads only checked-in files. It does not call a model, alter the
repository, or use network access.

## Recording script

**0:00 to 0:40, fixture**

Open `examples/evidence-traced-threat-model/fixture/system.yaml`. Point to the
unauthenticated route, wildcard S3 permissions, and request-body logging. Do not
name additional components because the fixture does not define them.

**0:40 to 1:30, baseline**

Open the first baseline response. Show that it discusses possible threats but
has no valid `system.yaml:line` citations. Explain that polished prose is hard
to audit when a reviewer cannot jump to the supporting code.

**1:30 to 3:20, skill-assisted response**

Open the first skill-assisted response. Follow one finding from its claim to the
cited fixture line. Show the assumptions, coverage gaps, and self-review. Explain
that the skill separates observed findings from missing runtime information.

**3:20 to 4:20, deterministic scoring**

Open the benchmark summary. Show the three baseline and three skill-assisted
attempts. State the measured result exactly: baseline 1.0/5 and skill-assisted
5.0/5. Mention that the benchmark uses one model and one synthetic fixture.

**4:20 to 5:00, close**

Run the walkthrough script. End with the practical rule: if a finding cannot
point to source, label it as an assumption or remove it.

## Optional fresh benchmark

A fresh six-attempt benchmark calls the configured Kiro model and can take
several minutes:

```bash
python3 benchmarks/run_evidence_benchmark.py \
  --output benchmarks/results/evidence-traced-threat-model/YYYY-MM-DD
```

Use a new output directory. The runner refuses to overwrite existing results.
