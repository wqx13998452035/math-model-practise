"""
粒子群优化算法 (PSO)
==================
用于优化烟幕弹投放策略的 PSO 算法实现。
"""

import numpy as np
from typing import Callable, Optional


class PSO:
    """粒子群优化算法。"""

    def __init__(self, n_particles: int = 50, n_iterations: int = 200,
                 w_start: float = 0.9, w_end: float = 0.4,
                 c1: float = 1.5, c2: float = 1.5,
                 seed: Optional[int] = None):
        """
        参数
        ----
        n_particles : int
            粒子数量，默认 50
        n_iterations : int
            迭代次数，默认 200
        w_start : float
            初始惯性权重，默认 0.9
        w_end : float
            最终惯性权重，默认 0.4
        c1 : float
            个体学习因子，默认 1.5
        c2 : float
            社会学习因子，默认 1.5
        seed : int or None
            随机种子
        """
        self.n_particles = n_particles
        self.n_iterations = n_iterations
        self.w_start = w_start
        self.w_end = w_end
        self.c1 = c1
        self.c2 = c2
        self.rng = np.random.RandomState(seed)

        # 记录优化过程
        self.best_fitness_history = []
        self.mean_fitness_history = []

    def optimize(self, fitness_func: Callable, n_dims: int,
                 bounds: list[tuple[float, float]],
                 constraint_func: Optional[Callable] = None,
                 penalty_coef: float = 100.0,
                 verbose: bool = True) -> tuple[np.ndarray, float]:
        """执行 PSO 优化。

        参数
        ----
        fitness_func : Callable
            适应度函数，输入粒子位置向量，输出适应度值（越大越好）
        n_dims : int
            搜索空间维度
        bounds : list[tuple[float, float]]
            每个维度的边界 [(lb1, ub1), (lb2, ub2), ...]
        constraint_func : Callable or None
            约束检查函数，输入粒子位置，返回违反约束的总量（0表示完全满足）
        penalty_coef : float
            惩罚系数，默认 100.0
        verbose : bool
            是否打印优化过程

        返回
        ----
        best_position : np.ndarray
            最优解
        best_fitness : float
            最优适应度值
        """
        n = self.n_particles
        dim = n_dims

        # 初始化粒子位置和速度
        lb = np.array([b[0] for b in bounds])
        ub = np.array([b[1] for b in bounds])

        positions = lb + (ub - lb) * self.rng.rand(n, dim)
        velocities = (ub - lb) * (self.rng.rand(n, dim) - 0.5) * 0.2

        # 初始化个体最优
        pbest_positions = positions.copy()
        pbest_fitness = np.full(n, -np.inf)

        # 初始化全局最优
        gbest_position = positions[0].copy()
        gbest_fitness = -np.inf

        # 主循环
        for iteration in range(self.n_iterations):
            # 计算惯性权重（线性递减）
            w = self.w_start - (self.w_start - self.w_end) * iteration / self.n_iterations

            # 评估每个粒子的适应度
            for i in range(n):
                pos = positions[i]

                # 计算适应度
                fitness = fitness_func(pos)

                # 约束处理（罚函数法）
                if constraint_func is not None:
                    violation = constraint_func(pos)
                    fitness -= penalty_coef * violation

                # 更新个体最优
                if fitness > pbest_fitness[i]:
                    pbest_fitness[i] = fitness
                    pbest_positions[i] = pos.copy()

                # 更新全局最优
                if fitness > gbest_fitness:
                    gbest_fitness = fitness
                    gbest_position = pos.copy()

            # 记录历史
            self.best_fitness_history.append(gbest_fitness)
            self.mean_fitness_history.append(np.mean(pbest_fitness))

            # 更新速度和位置
            r1 = self.rng.rand(n, dim)
            r2 = self.rng.rand(n, dim)

            velocities = (w * velocities
                          + self.c1 * r1 * (pbest_positions - positions)
                          + self.c2 * r2 * (gbest_position - positions))

            positions = positions + velocities

            # 边界处理（反射/吸收）
            for d in range(dim):
                # 超出下界
                mask_low = positions[:, d] < lb[d]
                positions[mask_low, d] = lb[d] + (lb[d] - positions[mask_low, d])
                velocities[mask_low, d] *= -0.5

                # 超出上界
                mask_high = positions[:, d] > ub[d]
                positions[mask_high, d] = ub[d] - (positions[mask_high, d] - ub[d])
                velocities[mask_high, d] *= -0.5

            # 打印进度
            if verbose and (iteration + 1) % 20 == 0:
                print(f"  Iteration {iteration + 1}/{self.n_iterations}, "
                      f"Best Fitness: {gbest_fitness:.4f}")

        return gbest_position, gbest_fitness


def decode_single_bomb(params: np.ndarray) -> dict:
    """解码单枚烟幕弹的决策变量。

    参数
    ----
    params : np.ndarray, shape (4,)
        [v_U, theta, t_drop, t_delay]

    返回
    ----
    decoded : dict
        包含 'speed', 'heading', 'drop_time', 'delay' 的字典
    """
    return {
        'speed': params[0],
        'heading': params[1],
        'drop_time': params[2],
        'delay': params[3],
    }


def decode_multi_bomb(params: np.ndarray, n_bombs: int) -> list[dict]:
    """解码多枚烟幕弹的决策变量。

    参数
    ----
    params : np.ndarray, shape (4*n_bombs,)
        每枚弹的 [v_U, theta, t_drop, t_delay] 拼接
    n_bombs : int
        烟幕弹数量

    返回
    ----
    decoded : list[dict]
        每枚弹的解码结果列表
    """
    bombs = []
    for i in range(n_bombs):
        start = i * 4
        bomb_params = params[start:start + 4]
        bombs.append(decode_single_bomb(bomb_params))
    return bombs


def decode_multi_drone_bomb(params: np.ndarray, n_drones: int,
                             n_bombs_per_drone: int) -> list[list[dict]]:
    """解码多无人机多烟幕弹的决策变量。

    编码格式：
    [v_U1, theta1, v_U2, theta2, ..., t_drop1, t_delay1, t_drop2, t_delay2, ...]

    参数
    ----
    params : np.ndarray
        决策变量
    n_drones : int
        无人机数量
    n_bombs_per_drone : int
        每架无人机的烟幕弹数量

    返回
    ----
    decoded : list[list[dict]]
        decoded[i][j] 表示第 i 架无人机的第 j 枚弹
    """
    # 前 n_drones*2 个变量是无人机的速度和航向
    drone_params = params[:n_drones * 2]
    # 剩余变量是烟幕弹的投放时间和延时
    bomb_params = params[n_drones * 2:]

    drones = []
    for i in range(n_drones):
        speed = drone_params[i * 2]
        heading = drone_params[i * 2 + 1]
        bombs = []
        for j in range(n_bombs_per_drone):
            idx = (i * n_bombs_per_drone + j) * 2
            bombs.append({
                'speed': speed,
                'heading': heading,
                'drop_time': bomb_params[idx],
                'delay': bomb_params[idx + 1],
            })
        drones.append(bombs)

    return drones


if __name__ == '__main__':
    # 简单测试：最大化 f(x) = -sum((x - 5)^2)
    def test_fitness(x):
        return -np.sum((x - 5.0) ** 2)

    bounds = [(0, 10), (0, 10)]
    pso = PSO(n_particles=30, n_iterations=100, seed=42)
    best_pos, best_fit = pso.optimize(test_fitness, 2, bounds, verbose=True)
    print(f"最优解: {best_pos}")
    print(f"最优适应度: {best_fit}")
    print(f"期望解: [5, 5], 期望适应度: 0")
