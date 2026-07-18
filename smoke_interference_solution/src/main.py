"""
End-to-end solver for 2025 CUMCM A: smoke interference deployment strategy.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
import openpyxl

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from drone import DRONE_INITIAL_POSITIONS, Drone
from geometry import occlusion_series, sample_target_points
from missile import Missile, create_all_missiles
from optimizer import PSO
from smoke import SmokeBomb
from visualization import plot_3d_scene, plot_occlusion_ratio_over_time, plot_pso_convergence


ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "results"
DOCS_DIR = ROOT / "docs"
TEMPLATE_DIR = Path("/home/wqx/A题/附件")
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
DOCS_DIR.mkdir(parents=True, exist_ok=True)

SMOKE_RADIUS = 10.0
THRESHOLD = 0.8
DT_FINAL = 0.1
DT_OPT = 0.3


@dataclass
class BombPlan:
    drone: str
    bomb_id: int
    target: str
    speed: float
    heading: float
    drop_time: float
    delay: float
    drop_pos: list[float]
    burst_time: float
    burst_pos: list[float]
    effective_time: float = 0.0


def round_float(value: float, digits: int = 6) -> float:
    return float(np.round(float(value), digits))


def sanitize_heading(theta: float) -> float:
    return float(theta % 360.0)


def make_drone(name: str, speed: float, heading: float) -> Drone:
    return Drone(name, DRONE_INITIAL_POSITIONS[name], speed=float(speed), heading=sanitize_heading(heading))


def make_bomb(drone_name: str, bomb_id: int, target: str, speed: float, heading: float, drop_time: float, delay: float) -> tuple[BombPlan, SmokeBomb]:
    drone = make_drone(drone_name, speed, heading)
    drop_time = float(drop_time)
    delay = float(delay)
    drop_pos = drone.position(drop_time)
    bomb = SmokeBomb(drop_pos, drop_time, drone.velocity.copy(), delay)
    plan = BombPlan(
        drone=drone_name,
        bomb_id=bomb_id,
        target=target,
        speed=round_float(speed),
        heading=round_float(sanitize_heading(heading)),
        drop_time=round_float(drop_time),
        delay=round_float(delay),
        drop_pos=[round_float(x) for x in drop_pos],
        burst_time=round_float(bomb.burst_time),
        burst_pos=[round_float(x) for x in bomb.burst_pos],
    )
    return plan, bomb


def evaluate(
    missiles: dict[str, Missile],
    bombs_by_target: dict[str, list[SmokeBomb]],
    target_points: np.ndarray,
    dt: float,
    threshold: float = THRESHOLD,
) -> tuple[float, dict[str, dict]]:
    total = 0.0
    details: dict[str, dict] = {}
    for name, missile in missiles.items():
        bombs = bombs_by_target.get(name, [])
        times, ratios, mask, duration, intervals = occlusion_series(
            missile, bombs, target_points, dt=dt, threshold=threshold
        )
        total += duration
        details[name] = {
            "duration": duration,
            "intervals": intervals,
            "times": times,
            "ratios": ratios,
            "mask": mask,
            "ratio_area": float(np.sum(ratios) * dt),
            "max_ratio": float(np.max(ratios)) if len(ratios) else 0.0,
        }
    return total, details


def evaluate_single_missile(missile: Missile, bombs: list[SmokeBomb], target_points: np.ndarray, dt: float) -> tuple[float, dict]:
    total, details = evaluate({missile.name: missile}, {missile.name: bombs}, target_points, dt)
    return total, details[missile.name]


def assign_individual_times(plans: list[BombPlan], missiles: dict[str, Missile], target_points: np.ndarray) -> None:
    for plan in plans:
        _, bomb = make_bomb(plan.drone, plan.bomb_id, plan.target, plan.speed, plan.heading, plan.drop_time, plan.delay)
        duration, _ = evaluate_single_missile(missiles[plan.target], [bomb], target_points, DT_FINAL)
        plan.effective_time = round_float(duration, 3)


def save_json(path: Path, data: dict) -> None:
    def default(obj):
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        if isinstance(obj, (np.float64, np.float32)):
            return float(obj)
        if isinstance(obj, (np.int64, np.int32)):
            return int(obj)
        raise TypeError(type(obj).__name__)

    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=default), encoding="utf-8")


def smoke_group(plans: list[BombPlan]) -> dict[str, list[SmokeBomb]]:
    grouped: dict[str, list[SmokeBomb]] = {}
    for plan in plans:
        _, bomb = make_bomb(plan.drone, plan.bomb_id, plan.target, plan.speed, plan.heading, plan.drop_time, plan.delay)
        grouped.setdefault(plan.target, []).append(bomb)
    return grouped


def plans_to_bombs(plans: list[BombPlan]) -> list[SmokeBomb]:
    bombs = []
    for plan in plans:
        _, bomb = make_bomb(plan.drone, plan.bomb_id, plan.target, plan.speed, plan.heading, plan.drop_time, plan.delay)
        bombs.append(bomb)
    return bombs


def write_result1(plans: list[BombPlan]) -> None:
    src = TEMPLATE_DIR / "result1.xlsx"
    dst = RESULTS_DIR / "result1.xlsx"
    shutil.copyfile(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb.active
    for row, plan in zip(range(2, 5), sorted(plans, key=lambda p: p.bomb_id)):
        ws.cell(row, 1).value = plan.heading
        ws.cell(row, 2).value = plan.speed
        ws.cell(row, 3).value = plan.bomb_id
        for j, val in enumerate(plan.drop_pos, start=4):
            ws.cell(row, j).value = val
        for j, val in enumerate(plan.burst_pos, start=7):
            ws.cell(row, j).value = val
        ws.cell(row, 10).value = plan.effective_time
    wb.save(dst)
    shutil.copyfile(dst, Path.cwd() / "result1.xlsx")


def write_result2(plans: list[BombPlan]) -> None:
    src = TEMPLATE_DIR / "result2.xlsx"
    dst = RESULTS_DIR / "result2.xlsx"
    shutil.copyfile(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb.active
    for row, plan in zip(range(2, 5), sorted(plans, key=lambda p: p.drone)):
        ws.cell(row, 1).value = plan.drone
        ws.cell(row, 2).value = plan.heading
        ws.cell(row, 3).value = plan.speed
        for j, val in enumerate(plan.drop_pos, start=4):
            ws.cell(row, j).value = val
        for j, val in enumerate(plan.burst_pos, start=7):
            ws.cell(row, j).value = val
        ws.cell(row, 10).value = plan.effective_time
    wb.save(dst)
    shutil.copyfile(dst, Path.cwd() / "result2.xlsx")


def write_result3(plans: list[BombPlan]) -> None:
    src = TEMPLATE_DIR / "result3.xlsx"
    dst = RESULTS_DIR / "result3.xlsx"
    shutil.copyfile(src, dst)
    wb = openpyxl.load_workbook(dst)
    ws = wb.active
    row = 2
    for plan in sorted(plans, key=lambda p: (p.drone, p.bomb_id)):
        ws.cell(row, 1).value = plan.drone
        ws.cell(row, 2).value = plan.heading
        ws.cell(row, 3).value = plan.speed
        ws.cell(row, 4).value = plan.bomb_id
        for j, val in enumerate(plan.drop_pos, start=5):
            ws.cell(row, j).value = val
        for j, val in enumerate(plan.burst_pos, start=8):
            ws.cell(row, j).value = val
        ws.cell(row, 11).value = plan.effective_time
        ws.cell(row, 12).value = plan.target
        row += 1
    wb.save(dst)
    shutil.copyfile(dst, Path.cwd() / "result3.xlsx")


def plot_problem(label: str, missiles: dict[str, Missile], plans: list[BombPlan], details: dict[str, dict], target_points: np.ndarray) -> None:
    for missile_name, detail in details.items():
        plot_occlusion_ratio_over_time(
            detail["times"],
            detail["ratios"],
            threshold=THRESHOLD,
            save_path=str(RESULTS_DIR / f"{label}_{missile_name}_occlusion.png"),
            title=f"{label.upper()} {missile_name} Occlusion",
        )

    drones = {p.drone: make_drone(p.drone, p.speed, p.heading) for p in plans}
    bombs = plans_to_bombs(plans)
    active_times = [p.burst_time for p in plans]
    t_current = float(np.median(active_times)) if active_times else 5.0
    times = np.linspace(0.0, max(m.T_arrival for m in missiles.values()), 160)
    plot_3d_scene(
        missiles,
        drones,
        bombs,
        times,
        t_current=t_current,
        target_points=target_points[:: max(1, len(target_points) // 150)],
        save_path=str(RESULTS_DIR / f"{label}_scene.png"),
    )


def constructive_candidates(drone_name: str, target_name: str, bomb_id: int, missile: Missile) -> list[BombPlan]:
    """Generate feasible plans by placing the burst point on missile-target sight lines."""
    candidates: list[BombPlan] = []
    drone_z = float(DRONE_INITIAL_POSITIONS[drone_name][2])
    target_center = np.array([0.0, 200.0, 5.0])
    t_values = np.linspace(4.0, min(missile.T_arrival - 2.0, 55.0), 70)
    lambdas = np.linspace(0.004, 0.055, 14)
    ages = [0.0, 3.0, 6.0, 9.0, 12.0, 15.0]

    for t_occ in t_values:
        missile_pos = missile.position(float(t_occ))
        for lam in lambdas:
            center = missile_pos + lam * (target_center - missile_pos)
            for age in ages:
                burst_time = float(t_occ - age)
                if burst_time <= 0.2:
                    continue
                burst_z = float(center[2] + 3.0 * age)
                if burst_z < 0.0 or burst_z >= drone_z:
                    continue
                delay = float(np.sqrt(2.0 * (drone_z - burst_z) / 9.8))
                drop_time = burst_time - delay
                if drop_time < 0.0:
                    continue
                drone_xy = DRONE_INITIAL_POSITIONS[drone_name][:2]
                delta_xy = center[:2] - drone_xy
                speed = float(np.linalg.norm(delta_xy) / burst_time)
                if speed < 70.0 or speed > 140.0:
                    continue
                heading = float(np.degrees(np.arctan2(delta_xy[1], delta_xy[0])) % 360.0)
                plan, bomb = make_bomb(drone_name, bomb_id, target_name, speed, heading, drop_time, delay)
                if bomb.burst_pos[2] >= 0.0 and bomb.burst_time <= missile.T_arrival:
                    candidates.append(plan)
    return candidates


def best_constructive_plans(
    drone_name: str,
    target_name: str,
    n_bombs: int,
    missiles: dict[str, Missile],
    target_points: np.ndarray,
    dt: float,
    min_gap: float = 1.0,
) -> list[BombPlan]:
    """Greedily choose constructive candidates that add the most union occlusion."""
    missile = missiles[target_name]
    all_candidates = constructive_candidates(drone_name, target_name, 1, missile)
    scored: list[tuple[float, BombPlan]] = []
    for cand in all_candidates:
        _, bomb = make_bomb(cand.drone, 1, cand.target, cand.speed, cand.heading, cand.drop_time, cand.delay)
        duration, detail = evaluate_single_missile(missile, [bomb], target_points, dt)
        score = duration + 0.03 * detail["ratio_area"] + 0.15 * detail["max_ratio"]
        if detail["max_ratio"] >= THRESHOLD:
            scored.append((score, cand))
    scored.sort(key=lambda item: item[0], reverse=True)

    chosen: list[BombPlan] = []
    chosen_bombs: list[SmokeBomb] = []
    pool = [cand for _, cand in scored[:160]]
    for bomb_id in range(1, n_bombs + 1):
        best_gain = -1.0
        best_plan = None
        best_bomb = None
        base_duration, _ = evaluate_single_missile(missile, chosen_bombs, target_points, dt) if chosen_bombs else (0.0, {})
        for cand in pool:
            if any(abs(cand.drop_time - p.drop_time) < min_gap for p in chosen):
                continue
            _, bomb = make_bomb(cand.drone, bomb_id, cand.target, cand.speed, cand.heading, cand.drop_time, cand.delay)
            duration, detail = evaluate_single_missile(missile, chosen_bombs + [bomb], target_points, dt)
            gain = duration - base_duration + 0.01 * detail["ratio_area"]
            if gain > best_gain:
                best_gain = gain
                best_plan = cand
                best_bomb = bomb
        if best_plan is not None and best_bomb is not None:
            best_plan.bomb_id = bomb_id
            chosen.append(best_plan)
            chosen_bombs.append(best_bomb)
    return chosen


def choose_better_single(
    pso_plan: BombPlan,
    constructive: list[BombPlan],
    missile: Missile,
    target_points: np.ndarray,
) -> tuple[BombPlan, SmokeBomb, float, dict]:
    candidates = [pso_plan] + constructive[:20]
    best = None
    for plan in candidates:
        _, bomb = make_bomb(plan.drone, plan.bomb_id, plan.target, plan.speed, plan.heading, plan.drop_time, plan.delay)
        duration, detail = evaluate_single_missile(missile, [bomb], target_points, DT_FINAL)
        if best is None or duration > best[2]:
            best = (plan, bomb, duration, detail)
    assert best is not None
    best[0].effective_time = round_float(best[2], 3)
    return best


def q1_fixed_strategy(target_points_final: np.ndarray) -> dict:
    missiles = create_all_missiles()
    plan, bomb = make_bomb("FY1", 1, "M1", 120.0, 180.0, 1.5, 3.6)
    duration, detail = evaluate_single_missile(missiles["M1"], [bomb], target_points_final, DT_FINAL)
    plan.effective_time = round_float(duration, 3)
    plot_problem("q1", {"M1": missiles["M1"]}, [plan], {"M1": detail}, target_points_final)
    result = {
        "problem": 1,
        "threshold": THRESHOLD,
        "total_effective_time": round_float(duration, 3),
        "intervals": detail["intervals"],
        "max_ratio": round_float(detail["max_ratio"], 3),
        "plan": asdict(plan),
    }
    save_json(RESULTS_DIR / "q1_result.json", result)
    return result


def pso_optimize(
    fitness_func,
    bounds: list[tuple[float, float]],
    seed: int,
    n_particles: int,
    n_iterations: int,
    constraint_func=None,
    label: str = "",
) -> tuple[np.ndarray, float, PSO]:
    pso = PSO(n_particles=n_particles, n_iterations=n_iterations, seed=seed, w_start=0.85, w_end=0.35, c1=1.6, c2=1.6)
    best_params, best_fitness = pso.optimize(
        fitness_func,
        n_dims=len(bounds),
        bounds=bounds,
        constraint_func=constraint_func,
        penalty_coef=40.0,
        verbose=False,
    )
    plot_pso_convergence(pso, save_path=str(RESULTS_DIR / f"{label}_pso_convergence.png"), title=f"{label.upper()} PSO")
    return best_params, float(best_fitness), pso


def q2_single_bomb(target_points_opt: np.ndarray, target_points_final: np.ndarray) -> tuple[list[BombPlan], dict]:
    missiles = create_all_missiles()
    missile = missiles["M1"]
    bounds = [(70.0, 140.0), (120.0, 240.0), (0.0, 20.0), (0.1, 12.0)]

    def fitness(x):
        plan, bomb = make_bomb("FY1", 1, "M1", x[0], x[1], x[2], x[3])
        if bomb.burst_pos[2] < 0.0 or bomb.burst_time > missile.T_arrival:
            return -1000.0
        duration, detail = evaluate_single_missile(missile, [bomb], target_points_opt, DT_OPT)
        return duration + 0.04 * detail["ratio_area"] + 0.2 * detail["max_ratio"]

    best, _, _ = pso_optimize(fitness, bounds, seed=11, n_particles=35, n_iterations=55, label="q2")
    pso_plan, _, = make_bomb("FY1", 1, "M1", best[0], best[1], best[2], best[3])
    constructive = best_constructive_plans("FY1", "M1", 1, missiles, target_points_opt, DT_OPT)
    plan, bomb, duration, detail = choose_better_single(pso_plan, constructive, missile, target_points_final)
    plot_problem("q2", {"M1": missile}, [plan], {"M1": detail}, target_points_final)
    result = {"problem": 2, "total_effective_time": round_float(duration, 3), "intervals": detail["intervals"], "plan": asdict(plan)}
    save_json(RESULTS_DIR / "q2_result.json", result)
    return [plan], result


def q3_fy1_three_bombs(target_points_opt: np.ndarray, target_points_final: np.ndarray, seed_plan: BombPlan | None = None) -> tuple[list[BombPlan], dict]:
    missiles = create_all_missiles()
    missile = missiles["M1"]
    bounds = [(70.0, 140.0), (120.0, 240.0)]
    for _ in range(3):
        bounds.extend([(0.0, 28.0), (0.1, 12.0)])

    def make_plans(x):
        return [make_bomb("FY1", k + 1, "M1", x[0], x[1], x[2 + 2 * k], x[3 + 2 * k])[0] for k in range(3)]

    def make_bombs(x):
        return [make_bomb("FY1", k + 1, "M1", x[0], x[1], x[2 + 2 * k], x[3 + 2 * k])[1] for k in range(3)]

    def violation(x):
        drops = sorted([x[2], x[4], x[6]])
        gap_v = sum(max(0.0, 1.0 - (drops[i] - drops[i - 1])) for i in range(1, 3))
        z_v = sum(max(0.0, -b.burst_pos[2] / 100.0) for b in make_bombs(x))
        return gap_v + z_v

    def fitness(x):
        bombs = make_bombs(x)
        if any(b.burst_time > missile.T_arrival or b.burst_pos[2] < 0.0 for b in bombs):
            return -1000.0
        duration, detail = evaluate_single_missile(missile, bombs, target_points_opt, DT_OPT)
        return duration + 0.035 * detail["ratio_area"] + 0.2 * detail["max_ratio"]

    best, _, _ = pso_optimize(fitness, bounds, seed=23, n_particles=45, n_iterations=70, constraint_func=violation, label="q3")
    pso_plans = make_plans(best)
    pso_bombs = make_bombs(best)
    constructive_plans = best_constructive_plans("FY1", "M1", 3, missiles, target_points_opt, DT_OPT)
    pso_duration, _ = evaluate_single_missile(missile, pso_bombs, target_points_final, DT_FINAL)
    constructive_bombs = plans_to_bombs(constructive_plans)
    constructive_duration, _ = evaluate_single_missile(missile, constructive_bombs, target_points_final, DT_FINAL)
    if constructive_duration > pso_duration:
        plans, bombs = constructive_plans, constructive_bombs
    else:
        plans, bombs = pso_plans, pso_bombs
    duration, detail = evaluate_single_missile(missile, bombs, target_points_final, DT_FINAL)
    assign_individual_times(plans, missiles, target_points_final)
    plot_problem("q3", {"M1": missile}, plans, {"M1": detail}, target_points_final)
    write_result1(plans)
    result = {
        "problem": 3,
        "total_effective_time": round_float(duration, 3),
        "intervals": detail["intervals"],
        "plans": [asdict(p) for p in plans],
    }
    save_json(RESULTS_DIR / "q3_result.json", result)
    return plans, result


def q4_three_drones(target_points_opt: np.ndarray, target_points_final: np.ndarray) -> tuple[list[BombPlan], dict]:
    missiles = create_all_missiles()
    missile = missiles["M1"]
    drone_names = ["FY1", "FY2", "FY3"]
    bounds: list[tuple[float, float]] = []
    for _ in drone_names:
        bounds.extend([(70.0, 140.0), (90.0, 270.0), (0.0, 35.0), (0.1, 12.0)])

    def make_all(x):
        plans, bombs = [], []
        for i, drone_name in enumerate(drone_names):
            j = 4 * i
            plan, bomb = make_bomb(drone_name, 1, "M1", x[j], x[j + 1], x[j + 2], x[j + 3])
            plans.append(plan)
            bombs.append(bomb)
        return plans, bombs

    def violation(x):
        _, bombs = make_all(x)
        return sum(max(0.0, -b.burst_pos[2] / 100.0) for b in bombs)

    def fitness(x):
        _, bombs = make_all(x)
        if any(b.burst_time > missile.T_arrival or b.burst_pos[2] < 0.0 for b in bombs):
            return -1000.0
        duration, detail = evaluate_single_missile(missile, bombs, target_points_opt, DT_OPT)
        return duration + 0.035 * detail["ratio_area"] + 0.2 * detail["max_ratio"]

    best, _, _ = pso_optimize(fitness, bounds, seed=37, n_particles=50, n_iterations=75, constraint_func=violation, label="q4")
    pso_plans, pso_bombs = make_all(best)
    constructive_plans = []
    for drone_name in drone_names:
        chosen = best_constructive_plans(drone_name, "M1", 1, missiles, target_points_opt, DT_OPT)
        constructive_plans.extend(chosen)
    constructive_bombs = plans_to_bombs(constructive_plans)
    pso_duration, _ = evaluate_single_missile(missile, pso_bombs, target_points_final, DT_FINAL)
    constructive_duration, _ = evaluate_single_missile(missile, constructive_bombs, target_points_final, DT_FINAL)
    if constructive_duration > pso_duration:
        plans, bombs = constructive_plans, constructive_bombs
    else:
        plans, bombs = pso_plans, pso_bombs
    duration, detail = evaluate_single_missile(missile, bombs, target_points_final, DT_FINAL)
    assign_individual_times(plans, missiles, target_points_final)
    plot_problem("q4", {"M1": missile}, plans, {"M1": detail}, target_points_final)
    write_result2(plans)
    result = {
        "problem": 4,
        "total_effective_time": round_float(duration, 3),
        "intervals": detail["intervals"],
        "plans": [asdict(p) for p in plans],
    }
    save_json(RESULTS_DIR / "q4_result.json", result)
    return plans, result


def q5_five_drones(target_points_opt: np.ndarray, target_points_final: np.ndarray) -> tuple[list[BombPlan], dict]:
    missiles = create_all_missiles()
    drone_names = ["FY1", "FY2", "FY3", "FY4", "FY5"]
    target_cycle = ["M1", "M1", "M2", "M1", "M2", "M3", "M1", "M2", "M3", "M2", "M3", "M1", "M3", "M2", "M1"]

    bounds: list[tuple[float, float]] = []
    for _ in drone_names:
        bounds.extend([(70.0, 140.0), (70.0, 290.0)])
    for _ in range(15):
        bounds.extend([(0.0, 42.0), (0.1, 12.0), (1.0, 3.999)])

    def decode_targets(x):
        targets = []
        for i in range(15):
            raw = int(np.clip(round(x[10 + i * 3 + 2]), 1, 3))
            targets.append(f"M{raw}")
        return targets

    def make_all(x):
        plans, grouped = [], {"M1": [], "M2": [], "M3": []}
        targets = decode_targets(x)
        for d, drone_name in enumerate(drone_names):
            speed = x[2 * d]
            heading = x[2 * d + 1]
            for k in range(3):
                idx = 10 + (d * 3 + k) * 3
                target = targets[d * 3 + k]
                plan, bomb = make_bomb(drone_name, k + 1, target, speed, heading, x[idx], x[idx + 1])
                plans.append(plan)
                grouped[target].append(bomb)
        return plans, grouped

    def violation(x):
        total = 0.0
        plans, grouped = make_all(x)
        for drone_name in drone_names:
            drops = sorted([p.drop_time for p in plans if p.drone == drone_name])
            total += sum(max(0.0, 1.0 - (drops[i] - drops[i - 1])) for i in range(1, len(drops)))
        for bombs in grouped.values():
            total += sum(max(0.0, -b.burst_pos[2] / 100.0) for b in bombs)
        return total

    def fitness(x):
        _, grouped = make_all(x)
        if any(b.burst_pos[2] < 0.0 for bombs in grouped.values() for b in bombs):
            return -1000.0
        total, details = evaluate(missiles, grouped, target_points_opt, dt=0.8)
        ratio_bonus = sum(v["ratio_area"] for v in details.values())
        max_bonus = sum(v["max_ratio"] for v in details.values())
        return total + 0.025 * ratio_bonus + 0.15 * max_bonus

    best, _, _ = pso_optimize(fitness, bounds, seed=51, n_particles=35, n_iterations=45, constraint_func=violation, label="q5")
    pso_plans, pso_grouped = make_all(best)
    constructive_plans: list[BombPlan] = []
    target_map = {
        "FY1": ["M1", "M1", "M1"],
        "FY2": ["M1", "M2", "M2"],
        "FY3": ["M1", "M3", "M3"],
        "FY4": ["M2", "M2", "M1"],
        "FY5": ["M3", "M3", "M2"],
    }
    for drone_name in drone_names:
        drone_plans: list[BombPlan] = []
        pools: dict[str, list[BombPlan]] = {}
        for target in sorted(set(target_map[drone_name])):
            pools[target] = best_constructive_plans(drone_name, target, 3, missiles, target_points_opt, DT_OPT)
        for target in target_map[drone_name]:
            for cand in pools.get(target, []):
                if all(abs(cand.drop_time - old.drop_time) >= 1.0 for old in drone_plans):
                    drone_plans.append(cand)
                    break
        if len(drone_plans) < 3:
            fallback_pool = [p for pool in pools.values() for p in pool]
            fallback_pool.sort(key=lambda p: p.effective_time, reverse=True)
            for cand in fallback_pool:
                if len(drone_plans) >= 3:
                    break
                if all(abs(cand.drop_time - old.drop_time) >= 1.0 for old in drone_plans):
                    drone_plans.append(cand)
        for idx, plan in enumerate(sorted(drone_plans[:3], key=lambda p: p.drop_time), start=1):
            plan.bomb_id = idx
            constructive_plans.append(plan)
    constructive_grouped = smoke_group(constructive_plans)
    pso_total, _ = evaluate(missiles, pso_grouped, target_points_final, dt=DT_FINAL)
    constructive_total, _ = evaluate(missiles, constructive_grouped, target_points_final, dt=DT_FINAL)
    if constructive_total > pso_total:
        plans, grouped = constructive_plans, constructive_grouped
    else:
        plans, grouped = pso_plans, pso_grouped
    total, details = evaluate(missiles, grouped, target_points_final, dt=DT_FINAL)
    assign_individual_times(plans, missiles, target_points_final)
    plot_problem("q5", missiles, plans, details, target_points_final)
    write_result3(plans)
    result = {
        "problem": 5,
        "total_effective_time": round_float(total, 3),
        "missile_times": {k: round_float(v["duration"], 3) for k, v in details.items()},
        "intervals": {k: v["intervals"] for k, v in details.items()},
        "plans": [asdict(p) for p in plans],
    }
    save_json(RESULTS_DIR / "q5_result.json", result)
    return plans, result


def write_readme() -> None:
    text = """# Smoke Interference Solution

Python工程用于求解2025年高教社杯A题《烟幕干扰弹的投放策略》。

## 运行

```bash
python3 smoke_interference_solution/src/main.py --all
```

也可单独运行：

```bash
python3 smoke_interference_solution/src/main.py --problem 1
```

## 输出

- `results/q1_result.json` 至 `results/q5_result.json`：每问策略和遮蔽时长。
- `results/result1.xlsx`、`result2.xlsx`、`result3.xlsx`：按附件模板填写的结果。
- `results/*_occlusion.png`：遮蔽比例时间曲线。
- `results/*_scene.png`：三维轨迹示意图。
- `docs/modeling_idea.md`：数学模型说明。
- `docs/final_report_outline.md`：论文写作提纲。

默认有效遮蔽阈值为圆柱采样点遮蔽比例 `0.8`，最终评价步长为 `0.1 s`。
"""
    (ROOT / "README.md").write_text(text, encoding="utf-8")


def write_final_report_outline(results: dict[str, dict]) -> None:
    q_lines = []
    for key in ["q1", "q2", "q3", "q4", "q5"]:
        if key in results:
            q_lines.append(f"- {key.upper()}：总有效遮蔽时间 {results[key]['total_effective_time']} s。")
    text = r"""# 论文材料提纲

## 摘要

围绕烟幕干扰弹投放策略，建立导弹、无人机、烟幕弹和烟幕云团的三维运动学模型；对圆柱形真目标表面离散采样，利用导弹-目标视线线段与烟幕球的相交关系判定遮蔽比例；以有效遮蔽时间最大为目标，采用粒子群优化算法依次求解单机单弹、单机多弹、多机协同和多导弹联合干扰策略。

## 问题重述

1. 给定 FY1 固定策略，计算对 M1 的有效遮蔽时长。
2. 优化 FY1 单枚烟幕弹对 M1 的投放策略。
3. 优化 FY1 三枚烟幕弹对 M1 的投放策略，并填写 `result1.xlsx`。
4. 优化 FY1、FY2、FY3 各一枚烟幕弹对 M1 的协同策略，并填写 `result2.xlsx`。
5. 优化 5 架无人机每架至多 3 枚烟幕弹对 M1、M2、M3 的联合干扰策略，并填写 `result3.xlsx`。

## 模型假设

- 导弹以 300 m/s 匀速直线飞向假目标。
- 无人机受领任务后瞬时调整航向，并以固定速度、固定高度、固定航向飞行。
- 烟幕弹脱离无人机后仅受重力作用，起爆后瞬时形成半径 10 m 的球状云团。
- 云团起爆后以 3 m/s 匀速下沉，有效持续 20 s。
- 忽略风、空气阻力、烟幕扩散非均匀性和导弹机动。

## 符号说明

| 符号 | 含义 |
|---|---|
| \(M_j(t)\) | 第 \(j\) 枚导弹在时刻 \(t\) 的位置 |
| \(U_i(t)\) | 第 \(i\) 架无人机在时刻 \(t\) 的位置 |
| \(D_{i,k}\) | 第 \(i\) 架无人机第 \(k\) 枚弹的投放点 |
| \(B_{i,k}\) | 起爆点 |
| \(C_{i,k}(t)\) | 起爆后云团球心 |
| \(\rho_j(t)\) | 第 \(j\) 枚导弹视角下真目标遮蔽比例 |
| \(I_j(t)\) | 有效遮蔽指示函数 |
| \(T_j\) | 对第 \(j\) 枚导弹的有效遮蔽时长 |

## 模型建立

建立导弹直线运动模型、无人机等高匀速模型、烟幕弹自由落体模型和云团匀速下沉模型。真实目标采用圆柱侧面和顶面采样点集合表示。对每个时刻，计算导弹到每个目标采样点的视线线段，若线段与任一有效烟幕球相交，则该采样点被遮蔽。遮蔽比例超过阈值时计入有效遮蔽时间。

## 算法设计

采用 PSO 实数编码。问题 2 编码为 `[v, theta, t_drop, delay]`；问题 3 共享 FY1 的 `[v, theta]` 并扩展三个投放时间和延迟；问题 4 为三架无人机各自的速度、航向、投放时间和延迟；问题 5 进一步加入五架无人机和最多十五枚弹的目标导弹分配。约束通过罚函数处理，包括速度范围、同机投放间隔、起爆点高度和有效时间窗口。

## 实验结果

__Q_LINES__

结果文件见 `smoke_interference_solution/results/`，附件格式文件已生成 `result1.xlsx`、`result2.xlsx`、`result3.xlsx`。

## 模型评价

优点：模型结构清晰，运动学和几何判定可解释，能够统一处理单弹、多弹、多机和多导弹问题；PSO 对非光滑目标函数适应性较好。  
不足：圆柱采样和时间离散会引入数值误差；PSO 不能保证全局最优；烟幕扩散、风场和导弹制导机动未纳入。  
改进：可增加自适应局部搜索、多随机种子稳定性检验、更高密度目标采样和风场扰动鲁棒性分析。
"""
    text = text.replace("__Q_LINES__", "\n".join(q_lines))
    (DOCS_DIR / "final_report_outline.md").write_text(text, encoding="utf-8")


def run_all() -> dict[str, dict]:
    target_points_opt = sample_target_points(n_theta=12, n_h=5, n_r=2)
    target_points_final = sample_target_points(n_theta=36, n_h=12, n_r=5)
    results: dict[str, dict] = {}
    results["q1"] = q1_fixed_strategy(target_points_final)
    _, results["q2"] = q2_single_bomb(target_points_opt, target_points_final)
    _, results["q3"] = q3_fy1_three_bombs(target_points_opt, target_points_final)
    _, results["q4"] = q4_three_drones(target_points_opt, target_points_final)
    _, results["q5"] = q5_five_drones(target_points_opt, target_points_final)
    write_readme()
    write_final_report_outline(results)
    save_json(RESULTS_DIR / "all_results_summary.json", results)
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description="Smoke interference strategy solver")
    parser.add_argument("--problem", type=int, choices=[1, 2, 3, 4, 5], default=1)
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()

    target_points_opt = sample_target_points(n_theta=12, n_h=5, n_r=2)
    target_points_final = sample_target_points(n_theta=36, n_h=12, n_r=5)
    if args.all:
        run_all()
        return

    if args.problem == 1:
        q1_fixed_strategy(target_points_final)
    elif args.problem == 2:
        q2_single_bomb(target_points_opt, target_points_final)
    elif args.problem == 3:
        q3_fy1_three_bombs(target_points_opt, target_points_final)
    elif args.problem == 4:
        q4_three_drones(target_points_opt, target_points_final)
    elif args.problem == 5:
        q5_five_drones(target_points_opt, target_points_final)


if __name__ == "__main__":
    main()
