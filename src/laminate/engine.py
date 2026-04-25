from __future__ import annotations

from dataclasses import dataclass
from math import cos, radians, sin, sqrt
from collections import defaultdict, Counter
from .models import DIMENSIONS, DAY_INDEX, DAY_ORDER, FiberType, Schedule, TimeBlock

@dataclass(frozen=True)
class AnalysisResult:
    schedule_name: str
    stiffness: dict[str, float]
    dominant_fiber: str
    balance_score: float
    symmetry_score: float
    delamination_risk: float
    shear_risk: float
    tsai_wu_index: float
    crash_probability: float
    warnings: list[str]
    recommendations: list[str]
    stress_map: list[dict[str, object]]

    @property
    def status(self) -> str:
        if self.crash_probability >= 0.75:
            return "critical"
        if self.crash_probability >= 0.5:
            return "strained"
        if self.crash_probability >= 0.3:
            return "watch"
        return "resilient"

class LaminateAnalyzer:
    """Classical laminate theory adapted to ordinary weekly schedules."""

    def analyze(self, schedule: Schedule) -> AnalysisResult:
        if not schedule.blocks:
            raise ValueError("schedule has no time blocks")
        stiffness = self.stiffness_matrix(schedule)
        dominant = self.dominant_fiber(schedule)
        balance = self.balance_score(schedule)
        symmetry = self.symmetry_score(schedule)
        delam = self.delamination_risk(schedule)
        stress_map = self.interlaminar_stress_map(schedule)
        shear = max((float(item["stress"]) for item in stress_map), default=0.0)
        tsai = self.tsai_wu_index(stiffness, balance, symmetry, delam, shear, schedule.matrix_resilience)
        crash = min(0.98, max(0.02, 0.12 + 0.44 * tsai + 0.18 * delam + 0.16 * shear + 0.10 * (1 - symmetry)))
        warnings = self._warnings(dominant, balance, symmetry, delam, shear, tsai)
        recs = self._recommendations(schedule, dominant, stiffness, balance, symmetry, delam, shear)
        return AnalysisResult(schedule.name, stiffness, dominant, balance, symmetry, delam, shear, tsai, crash, warnings, recs, stress_map)

    def stiffness_matrix(self, schedule: Schedule) -> dict[str, float]:
        totals = {d: 0.0 for d in DIMENSIONS}
        total_hours = sum(b.duration * max(0.1, b.load) for b in schedule.blocks)
        for block in schedule.blocks:
            fiber = schedule.fibers[block.fiber]
            theta = radians(block.angle)
            axial = cos(theta) ** 2
            transverse = sin(theta) ** 2
            off_axis_bonus = 0.75 + 0.25 * sin(2 * theta) ** 2
            weight = block.duration * max(0.1, block.load)
            for dim in DIMENSIONS:
                base = fiber.strength(dim)
                # Focus/maintenance prefer axial periods; social/creative/flex/recovery benefit from off-axis distribution.
                if dim in {"focus", "maintenance"}:
                    orientation = 0.65 + 0.35 * axial
                elif dim in {"social", "creativity", "flexibility"}:
                    orientation = 0.65 + 0.35 * off_axis_bonus
                else:
                    orientation = 0.65 + 0.35 * transverse
                totals[dim] += base * orientation * weight
        return {d: round(min(1.0, totals[d] / max(total_hours, 0.01)), 3) for d in DIMENSIONS}

    def dominant_fiber(self, schedule: Schedule) -> str:
        hours = Counter()
        for b in schedule.blocks:
            hours[b.fiber] += b.duration * max(0.1, b.load)
        return hours.most_common(1)[0][0]

    def balance_score(self, schedule: Schedule) -> float:
        hours = Counter()
        for b in schedule.blocks:
            hours[b.fiber] += b.duration * max(0.1, b.load)
        total = sum(hours.values())
        if total <= 0 or len(hours) == 1:
            return 0.0
        shares = [v / total for v in hours.values()]
        ideal = 1 / len(schedule.fibers)
        deviation = sum(abs(hours.get(name, 0) / total - ideal) for name in schedule.fibers)
        return round(max(0.0, 1.0 - deviation / 1.6), 3)

    def symmetry_score(self, schedule: Schedule) -> float:
        if not schedule.blocks:
            return 0.0
        pairs = 0
        matched = 0.0
        by_day = defaultdict(list)
        for b in schedule.blocks:
            by_day[b.day[:3].lower()].append(b)
        for blocks in by_day.values():
            morning = [b for b in blocks if (b.start + b.end) / 2 <= 12]
            evening = [b for b in blocks if (b.start + b.end) / 2 > 12]
            if not morning or not evening:
                continue
            pairs += 1
            m = Counter(b.fiber for b in morning)
            e = Counter(b.fiber for b in evening)
            overlap = sum(min(m[k], e[k]) for k in set(m) | set(e))
            matched += overlap / max(sum(m.values()), sum(e.values()))
        return round(matched / pairs if pairs else 0.45, 3)

    def delamination_risk(self, schedule: Schedule) -> float:
        daily = self._daily_dominants(schedule)
        if not daily:
            return 0.0
        longest = 1
        current = 1
        for a, b in zip(daily, daily[1:]):
            if a and b and a == b:
                current += 1
                longest = max(longest, current)
            else:
                current = 1
        overload = max(Counter(x for x in daily if x).values(), default=0) / max(1, len(daily))
        consecutive = max(0, longest - 2) / 4
        return round(min(1.0, 0.55 * consecutive + 0.45 * overload), 3)

    def interlaminar_stress_map(self, schedule: Schedule) -> list[dict[str, object]]:
        out=[]
        blocks=schedule.blocks
        for prev, nxt in zip(blocks, blocks[1:]):
            if prev.day != nxt.day and DAY_INDEX.get(nxt.day[:3].lower(), 0) - DAY_INDEX.get(prev.day[:3].lower(), 0) > 1:
                continue
            a=schedule.fibers[prev.fiber]
            b=schedule.fibers[nxt.fiber]
            angle_gap=abs(prev.angle-nxt.angle)/180
            property_gap=self._fiber_gap(a,b)
            tolerance=(a.shear_tolerance+b.shear_tolerance)/2
            rest_gap=max(0.0, nxt.start-prev.end) if prev.day==nxt.day else 8.0
            rest_relief=min(0.25, rest_gap/24)
            stress=max(0.0, (0.45*angle_gap+0.55*property_gap)*(1.2-tolerance)-rest_relief)
            out.append({"from": prev.fiber, "to": nxt.fiber, "day": nxt.day, "stress": round(min(1.0, stress),3)})
        return out

    def tsai_wu_index(self, stiffness: dict[str,float], balance: float, symmetry: float, delam: float, shear: float, matrix: float) -> float:
        weak_axis = 1 - min(stiffness.values())
        anisotropy = max(stiffness.values()) - min(stiffness.values())
        matrix_gap = 1 - max(0.0, min(1.0, matrix))
        # Quadratic interaction: each stress alone can be tolerable, combined stresses fail the laminate.
        index = sqrt((0.85*weak_axis)**2 + (0.7*anisotropy)**2 + (0.75*(1-balance))**2 + (0.8*(1-symmetry))**2 + (0.9*delam)**2 + (0.9*shear)**2 + (0.45*matrix_gap)**2)
        return round(min(1.5, index), 3)

    def _fiber_gap(self, a: FiberType, b: FiberType) -> float:
        diffs=[abs(a.strength(d)-b.strength(d)) for d in DIMENSIONS]
        return sum(diffs)/len(diffs)

    def _daily_dominants(self, schedule: Schedule) -> list[str | None]:
        by_day={d.lower(): Counter() for d in DAY_ORDER}
        for b in schedule.blocks:
            key=b.day[:3].title()
            if key in DAY_ORDER:
                by_day[key.lower()][b.fiber]+=b.duration*max(0.1,b.load)
        result=[]
        for d in DAY_ORDER:
            c=by_day[d.lower()]
            result.append(c.most_common(1)[0][0] if c else None)
        return result

    def _warnings(self, dominant, balance, symmetry, delam, shear, tsai):
        w=[]
        if balance < 0.45: w.append(f"Dominant-fiber imbalance: {dominant} is carrying too much of the laminate.")
        if symmetry < 0.4: w.append("Asymmetric stacking: mornings and evenings do not reinforce each other.")
        if delam > 0.55: w.append("Delamination risk: repeated same-fiber days may separate work layers into burnout.")
        if shear > 0.45: w.append("High interlaminar shear: context switches are mechanically expensive.")
        if tsai > 0.9: w.append("Tsai-Wu failure index exceeds safe design margin.")
        return w or ["Laminate is within safe design margin; monitor unexpected load spikes."]

    def _recommendations(self, schedule, dominant, stiffness, balance, symmetry, delam, shear):
        rec=[]
        weakest=min(stiffness, key=stiffness.get)
        rec.append(f"Add a {weakest} ply in the next open low-stress block to improve the weakest axis.")
        if balance < 0.55: rec.append(f"Reduce consecutive {dominant} plies; alternate with recovery or maintenance layers.")
        if shear > 0.45: rec.append("Insert a transition buffer between high-gap fibers such as deep work → social/admin.")
        if symmetry < 0.45: rec.append("Mirror one morning intention with a short evening closure ritual to reduce residual stress.")
        if delam > 0.5: rec.append("Move one dominant-fiber block earlier in the week and replace it with health/recovery before the weekend.")
        return rec[:5]

def demo_schedule() -> Schedule:
    fibers=[
        FiberType("Deep Work", {"focus": .95, "flexibility": .25, "creativity": .65, "social": .1, "maintenance": .35, "recovery": .1}, .42, .45),
        FiberType("Admin", {"focus": .35, "flexibility": .65, "creativity": .15, "social": .35, "maintenance": .9, "recovery": .15}, .68, .25),
        FiberType("Creative", {"focus": .55, "flexibility": .6, "creativity": .95, "social": .25, "maintenance": .2, "recovery": .25}, .5, .35),
        FiberType("Social", {"focus": .15, "flexibility": .75, "creativity": .45, "social": .95, "maintenance": .25, "recovery": .25}, .45, .4),
        FiberType("Health", {"focus": .3, "flexibility": .5, "creativity": .3, "social": .2, "maintenance": .45, "recovery": .95}, .8, .1),
    ]
    blocks=[
        TimeBlock("Mon",9,12,"Deep Work"), TimeBlock("Mon",13,15,"Admin"), TimeBlock("Mon",18,19,"Health"),
        TimeBlock("Tue",9,12,"Deep Work"), TimeBlock("Tue",13,16,"Deep Work"),
        TimeBlock("Wed",9,11,"Creative"), TimeBlock("Wed",12,14,"Social"), TimeBlock("Wed",17,18,"Health"),
        TimeBlock("Thu",9,12,"Deep Work"), TimeBlock("Thu",14,16,"Admin"),
        TimeBlock("Fri",10,12,"Creative"), TimeBlock("Fri",13,15,"Social"), TimeBlock("Sat",10,11,"Health"),
    ]
    return Schedule({f.name:f for f in fibers}, blocks, .67, "demo laminate")
