# Laminate — Composite Materials Science for Productivity Architecture

Laminate is a Python CLI that treats a weekly schedule like a fiber-reinforced composite material. Task types become **fibers**, the routine/environment is the **matrix**, time blocks become **plies**, context switches become **interlaminar shear**, and burnout risk becomes a **Tsai-Wu-style failure index**.

Instead of saying “try harder,” Laminate says things like: your week is unidirectional, high-shear, and delamination-prone; add a recovery ply before the weekend.

## Install

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

## Usage

Run the built-in demo:

```bash
laminate analyze
laminate analyze --json
laminate analyze --stress
```

Create a schedule file, then analyze it:

```bash
laminate sample my-week.json
laminate analyze my-week.json
laminate balance my-week.json
```

A schedule JSON contains fiber definitions and time blocks:

```json
{
  "name": "my resilient week",
  "matrix_resilience": 0.67,
  "fibers": [
    {"name": "Deep Work", "strengths": {"focus": 0.95, "creativity": 0.65}, "shear_tolerance": 0.42},
    {"name": "Health", "strengths": {"recovery": 0.95, "maintenance": 0.45}, "shear_tolerance": 0.8}
  ],
  "blocks": [
    {"day": "Mon", "start": 9, "end": 12, "fiber": "Deep Work"},
    {"day": "Mon", "start": 18, "end": 19, "fiber": "Health"}
  ]
}
```

## What it computes

- **Stiffness matrix** across focus, flexibility, creativity, social, maintenance, and recovery axes
- **Dominant fiber** and balance score
- **Symmetric schedule check** for morning/evening reinforcement
- **Delamination risk** from repeated same-fiber days
- **Interlaminar shear map** for expensive context switches
- **Tsai-Wu failure index** and crash probability
- Concrete balanced-laminate recommendations

## Test

```bash
python -m pytest tests/ -q
```

## Architecture

- `src/laminate/models.py` — schedule, fiber, and time-block data models
- `src/laminate/engine.py` — laminate-theory-inspired analysis engine
- `src/laminate/cli.py` — argparse CLI and report rendering
- `tests/` — unit and CLI tests

Built via automated spec tournament. Spec: `~/specs/080-laminate-composite-materials-productivity.md`.
