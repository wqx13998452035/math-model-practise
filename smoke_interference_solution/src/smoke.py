"""
烟幕干扰弹运动模型
================
定义烟幕弹的投放、自由下落、爆炸、云团下沉等过程。
"""

import numpy as np


# 重力加速度
G = 9.8  # m/s²


class SmokeBomb:
    """烟幕干扰弹类，描述单枚烟幕弹的完整运动过程。"""

    def __init__(self, drop_pos: np.ndarray, drop_time: float,
                 velocity_at_drop: np.ndarray, delay: float):
        """
        参数
        ----
        drop_pos : np.ndarray, shape (3,)
            投放位置 (x, y, z)
        drop_time : float
            投放时刻，单位 s
        velocity_at_drop : np.ndarray, shape (3,)
            投放瞬间的速度矢量（即无人机速度矢量）
        delay : float
            引信延时，单位 s，范围 [0.5, 20]
        """
        self.drop_pos = drop_pos.astype(np.float64)
        self.drop_time = drop_time
        self.v0 = velocity_at_drop.astype(np.float64)
        self.delay = delay

        # 爆炸时刻
        self.burst_time = drop_time + delay

        # 爆炸位置
        # 自由下落：S(t) = D + v0 * t + 0.5 * (0,0,-g) * t²
        gravity = np.array([0.0, 0.0, -G])
        self.burst_pos = (drop_pos + self.v0 * delay
                          + 0.5 * gravity * delay ** 2)

        # 烟幕球半径
        self.radius = 10.0  # m

        # 下沉速度
        self.sink_speed = 3.0  # m/s

        # 有效持续时间
        self.effective_duration = 20.0  # s

        # 有效时间区间 [burst_time, burst_time + 20]
        self.start_time = self.burst_time
        self.end_time = self.burst_time + self.effective_duration

    def sphere_center(self, t: float) -> np.ndarray:
        """计算 t 时刻烟幕球的球心位置。

        参数
        ----
        t : float
            时间，单位 s

        返回
        ----
        center : np.ndarray, shape (3,)
            t 时刻烟幕球球心坐标
        """
        if t < self.burst_time:
            # 尚未爆炸，返回 None 表示无效
            return None

        dt = t - self.burst_time
        # 球心从爆炸位置开始匀速下沉
        center = self.burst_pos + np.array([0.0, 0.0, -self.sink_speed]) * dt
        return center

    def is_active(self, t: float) -> bool:
        """判断 t 时刻烟幕弹是否在有效期内。"""
        return self.start_time <= t <= self.end_time

    def __repr__(self) -> str:
        return (f"SmokeBomb(drop_time={self.drop_time:.2f}s, "
                f"delay={self.delay:.2f}s, "
                f"burst_time={self.burst_time:.2f}s, "
                f"burst_pos=({self.burst_pos[0]:.1f}, "
                f"{self.burst_pos[1]:.1f}, {self.burst_pos[2]:.1f}), "
                f"active=[{self.start_time:.2f}, {self.end_time:.2f}])")


def compute_smoke_trajectory(drop_pos: np.ndarray, drop_time: float,
                              v_drone: np.ndarray, delay: float,
                              t_start: float, t_end: float, dt: float = 0.1
                              ) -> list[tuple[float, np.ndarray]]:
    """计算烟幕弹的完整轨迹（用于可视化）。

    参数
    ----
    drop_pos : np.ndarray
        投放位置
    drop_time : float
        投放时刻
    v_drone : np.ndarray
        投放时无人机速度
    delay : float
        引信延时
    t_start : float
        起始时间
    t_end : float
        结束时间
    dt : float
        时间步长

    返回
    ----
    trajectory : list[tuple[float, np.ndarray]]
        (时间, 位置) 列表
    """
    bomb = SmokeBomb(drop_pos, drop_time, v_drone, delay)
    trajectory = []
    gravity = np.array([0.0, 0.0, -G])

    t = t_start
    while t <= t_end:
        if t < drop_time:
            # 投放前，位置无效
            pos = None
        elif t < bomb.burst_time:
            # 自由下落阶段
            dt_local = t - drop_time
            pos = (drop_pos + v_drone * dt_local
                   + 0.5 * gravity * dt_local ** 2)
        else:
            # 爆炸后，烟幕球下沉
            pos = bomb.sphere_center(t)

        trajectory.append((t, pos))
        t += dt

    return trajectory


if __name__ == '__main__':
    # 简单测试
    drop_pos = np.array([10000.0, 500.0, 1800.0])
    v_drone = np.array([100.0, 0.0, 0.0])
    bomb = SmokeBomb(drop_pos, drop_time=10.0, velocity_at_drop=v_drone,
                     delay=5.0)
    print(bomb)

    # 测试不同时刻的球心位置
    for t in [14.0, 15.0, 20.0, 30.0, 35.0]:
        center = bomb.sphere_center(t)
        if center is not None:
            print(f"  t={t:.1f}s: center=({center[0]:.1f}, {center[1]:.1f}, "
                  f"{center[2]:.1f}), active={bomb.is_active(t)}")
        else:
            print(f"  t={t:.1f}s: not yet burst")
