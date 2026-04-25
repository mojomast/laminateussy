from __future__ import annotations

import argparse, json, sys
from pathlib import Path
from .engine import LaminateAnalyzer, demo_schedule
from .models import Schedule, DIMENSIONS

def build_parser() -> argparse.ArgumentParser:
    p=argparse.ArgumentParser(prog="laminate", description="Composite-materials productivity architecture CLI")
    sub=p.add_subparsers(dest="command")
    a=sub.add_parser("analyze", help="analyze a schedule JSON file (or demo if omitted)")
    a.add_argument("path", nargs="?", help="schedule JSON path")
    a.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    a.add_argument("--stress", action="store_true", help="include full stress transition map")
    s=sub.add_parser("sample", help="write a sample schedule JSON")
    s.add_argument("path", nargs="?", default="laminate-sample.json")
    b=sub.add_parser("balance", help="print a concise balanced-laminate suggestion")
    b.add_argument("path", nargs="?", help="schedule JSON path")
    b.add_argument("--json", action="store_true")
    return p

def result_to_dict(r):
    return {
        "schedule": r.schedule_name,
        "status": r.status,
        "stiffness": r.stiffness,
        "dominant_fiber": r.dominant_fiber,
        "balance_score": r.balance_score,
        "symmetry_score": r.symmetry_score,
        "delamination_risk": r.delamination_risk,
        "shear_risk": r.shear_risk,
        "tsai_wu_index": r.tsai_wu_index,
        "crash_probability": r.crash_probability,
        "warnings": r.warnings,
        "recommendations": r.recommendations,
        "stress_map": r.stress_map,
    }

def load_schedule(path):
    return Schedule.from_json_file(path) if path else demo_schedule()

def render_text(r, include_stress=False):
    lines=[]
    lines.append(f"Laminate analysis: {r.schedule_name}")
    lines.append(f"Status: {r.status.upper()}  crash probability: {r.crash_probability:.0%}  Tsai-Wu index: {r.tsai_wu_index:.2f}")
    lines.append(f"Dominant fiber: {r.dominant_fiber}")
    lines.append("")
    lines.append("Stiffness matrix (adapted productivity axes):")
    for d in DIMENSIONS:
        score=r.stiffness[d]
        bar="█"*int(score*20)
        lines.append(f"  {d:12} {score:0.2f} {bar}")
    lines.append("")
    lines.append(f"Balance: {r.balance_score:.2f} | Symmetry: {r.symmetry_score:.2f} | Delamination: {r.delamination_risk:.2f} | Max shear: {r.shear_risk:.2f}")
    lines.append("")
    lines.append("Warnings:")
    for w in r.warnings: lines.append(f"  - {w}")
    lines.append("Recommendations:")
    for rec in r.recommendations: lines.append(f"  - {rec}")
    if include_stress:
        lines.append("")
        lines.append("Interlaminar stress map:")
        for item in r.stress_map:
            lines.append(f"  {item['day']}: {item['from']} → {item['to']} stress={item['stress']:.2f}")
    return "\n".join(lines)

def command_analyze(args):
    schedule=load_schedule(args.path)
    result=LaminateAnalyzer().analyze(schedule)
    if args.json:
        print(json.dumps(result_to_dict(result), indent=2))
    else:
        print(render_text(result, include_stress=args.stress))
    return 0

def command_sample(args):
    path=Path(args.path)
    demo_schedule().write_json(path)
    print(f"Wrote sample laminate schedule to {path}")
    return 0

def command_balance(args):
    schedule=load_schedule(args.path)
    result=LaminateAnalyzer().analyze(schedule)
    payload={"weakest_axis": min(result.stiffness, key=result.stiffness.get), "dominant_fiber": result.dominant_fiber, "recommendations": result.recommendations}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(f"Weakest axis: {payload['weakest_axis']}")
        print(f"Dominant fiber to counterbalance: {payload['dominant_fiber']}")
        for rec in payload["recommendations"]:
            print(f"- {rec}")
    return 0

def main(argv=None):
    parser=build_parser()
    args=parser.parse_args(argv)
    command=getattr(args,"command",None) or "analyze"
    if command == "analyze": return command_analyze(args)
    if command == "sample": return command_sample(args)
    if command == "balance": return command_balance(args)
    parser.print_help(); return 1

if __name__ == "__main__":
    raise SystemExit(main())
