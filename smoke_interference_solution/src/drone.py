"""
无人机运动模型
============
定义无人机的初始位置、航向、速度、位置计算等。
"""

import numpy as np


class Drone:
    """无人机类，描述单架无人机的运动轨迹。"""

    def __init__(self, name: str, pos0: np.ndarray,
                 speed: float = 100.0, heading: float = 0.0):
        """
        参数
        ----
        name : str
            无人机编号，如 'FY1', 'FY2', 'FY3', 'FY4', 'FY5'
        pos0 : np.ndarray, shape (3,)
            初始位置 (x, y, z)，单位 m
        speed : float
            飞行速度，范围 [70, 140] m/s
        heading : float
            航向角，单位 度（°），以x轴正向为0°，逆时针为正
        """
        self.name = name
        self.pos0 = pos0.astype(np.float64)
        self.speed = speed
        self.heading = heading  # 度

        # 航向角转弧度
        self.heading_rad = np.deg2rad(heading)

        # 水平速度分量
        self.vx = speed * np.cos(self.heading_rad)
        self.vy = speed * np.sin(self.heading_rad)

        # 无人机保持等高度飞行，z 不变
        self.vz = 0.0

        self.velocity = np.array([self.vx, self.vy, self.vz])

    def position(self, t: float) -> np.ndarray:
        """计算 t 时刻无人机的位置。

        参数
        ----
        t : float
            时间，单位 s

        返回
        ----
        pos : np.ndarray, shape (3,)
            t 时刻无人机的 (x, y, z) 坐标
        """
        return self.pos0 + self.velocity * t

    def set_speed(self, speed: float):
        """设置无人机速度。"""
        self.speed = speed
        self.vx = speed * np.cos(self.heading_rad)
        self.vy = speed * np.sin(self.heading_rad)
        self.velocity = np.array([self.vx, self.vy, self.vz])

    def set_heading(self, heading: float):
        """设置无人机航向角（度）。"""
        self.heading = heading
        self.heading_rad = np.deg2rad(heading)
        self.vx = self.speed * np.cos(self.heading_rad)
        self.vy = self.speed * np.sin(self.heading_rad)
        self.velocity = np.array([self.vx, self.vy, self.vz])

    def __repr__(self) -> str:
        return (f"Drone({self.name}, pos0={self.pos0}, "
                f"speed={self.speed:.1f} m/s, heading={self.heading:.1f}°, "
                f"v=({self.vx:.1f}, {self.vy:.1f}, 0))")


# 五架无人机的初始位置（根据题目数据）
DRONE_INITIAL_POSITIONS = {
    'FY1': np.array([17800.0, 0.0, 1800.0]),
    'FY2': np.array([12000.0, 1400.0, 1400.0]),
    'FY3': np.array([6000.0, -3000.0, 700.0]),
    'FY4': np.array([11000.0, 2000.0, 1800.0]),
    'FY5': np.array([13000.0, -2000.0, 1300.0]),
}


def create_all_drones(speed: float = 100.0, heading: float = 0.0) -> dict[str, Drone]:
    """创建五架无人机实例。

    参数
    ----
    speed : float
        初始速度，默认 100 m/s
    heading : float
        初始航向角，默认 0°

    返回
    ----
    drones : dict[str, Drone]
        无人机名称到无人机实例的映射
    """
    drones = {}
    for name, pos0 in DRONE_INITIAL_POSITIONS.items():
        drones[name] = Drone(name, pos0, speed, heading)
    return drones


if __name__ == '__main__':
    # 简单测试
    drones = create_all_drones(speed=100.0, heading=0.0)
    for d in drones.values():
        print(d)
        print(f"  t=0:  {d.position(0)}")
        print(f"  t=10: {d.position(10)}")
