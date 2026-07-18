"""
导弹运动模型
============
定义导弹的初始位置、飞行方向、位置计算等。
"""

import numpy as np


class Missile:
    """导弹类，描述单枚导弹的运动轨迹。"""

    def __init__(self, name: str, pos0: np.ndarray, speed: float = 300.0):
        """
        参数
        ----
        name : str
            导弹编号，如 'M1', 'M2', 'M3'
        pos0 : np.ndarray, shape (3,)
            初始位置 (x, y, z)，单位 m
        speed : float
            飞行速度，默认 300 m/s
        """
        self.name = name
        self.pos0 = pos0.astype(np.float64)
        self.speed = speed

        # 目标点为假目标 (0, 0, 0)
        self.target = np.array([0.0, 0.0, 0.0])

        # 方向向量：从初始位置指向假目标
        direction = self.target - self.pos0
        self.direction = direction / np.linalg.norm(direction)

        # 速度向量
        self.velocity = self.direction * self.speed

        # 到达假目标的时间
        self.T_arrival = np.linalg.norm(self.pos0) / self.speed

    def position(self, t: float) -> np.ndarray:
        """计算 t 时刻导弹的位置。

        参数
        ----
        t : float
            时间，单位 s，t=0 为雷达发现时刻

        返回
        ----
        pos : np.ndarray, shape (3,)
            t 时刻导弹的 (x, y, z) 坐标
        """
        return self.pos0 + self.velocity * t

    def distance_to_target(self, t: float) -> float:
        """计算 t 时刻导弹到假目标的距离。"""
        return np.linalg.norm(self.position(t) - self.target)

    def __repr__(self) -> str:
        return (f"Missile({self.name}, pos0={self.pos0}, "
                f"v={self.velocity}, T_arrival={self.T_arrival:.2f}s)")


# 三枚导弹的初始位置（根据题目数据）
MISSILE_INITIAL_POSITIONS = {
    'M1': np.array([20000.0, 0.0, 2000.0]),
    'M2': np.array([19000.0, 600.0, 2100.0]),
    'M3': np.array([18000.0, -600.0, 1900.0]),
}


def create_all_missiles(speed: float = 300.0) -> dict[str, Missile]:
    """创建三枚导弹实例。

    参数
    ----
    speed : float
        导弹飞行速度，默认 300 m/s

    返回
    ----
    missiles : dict[str, Missile]
        导弹名称到导弹实例的映射
    """
    missiles = {}
    for name, pos0 in MISSILE_INITIAL_POSITIONS.items():
        missiles[name] = Missile(name, pos0, speed)
    return missiles


if __name__ == '__main__':
    # 简单测试
    missiles = create_all_missiles()
    for m in missiles.values():
        print(m)
        # 测试 t=0 和 t=10 时的位置
        print(f"  t=0:  {m.position(0)}")
        print(f"  t=10: {m.position(10)}")
        print(f"  t=T_arrival: {m.position(m.T_arrival)} (应接近 (0,0,0))")
