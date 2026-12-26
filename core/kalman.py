"""Constant-velocity 2-D Kalman filter for approximate tabletop tracking."""
from __future__ import annotations

import numpy as np


class ConstantVelocityKalman:
    """State is [x_mm, y_mm, vx_mm_s, vy_mm_s]."""

    def __init__(self, x_mm: float, y_mm: float, position_variance: float = 25.0):
        self.state = np.array([x_mm, y_mm, 0.0, 0.0], dtype=float)
        self.covariance = np.diag([position_variance, position_variance, 400.0, 400.0])
        self.measurement_noise = np.diag([16.0, 16.0])
        self.process_noise_scale = 12.0

    def predict(self, dt_seconds: float) -> tuple[np.ndarray, np.ndarray]:
        dt = max(0.001, min(float(dt_seconds), 1.0))
        transition = np.array(
            [[1, 0, dt, 0], [0, 1, 0, dt], [0, 0, 1, 0], [0, 0, 0, 1]],
            dtype=float,
        )
        q = self.process_noise_scale * np.array(
            [
                [dt**4 / 4, 0, dt**3 / 2, 0],
                [0, dt**4 / 4, 0, dt**3 / 2],
                [dt**3 / 2, 0, dt**2, 0],
                [0, dt**3 / 2, 0, dt**2],
            ],
            dtype=float,
        )
        self.state = transition @ self.state
        self.covariance = transition @ self.covariance @ transition.T + q
        return self.state.copy(), self.covariance.copy()

    def update(self, x_mm: float, y_mm: float) -> tuple[np.ndarray, np.ndarray]:
        observation_matrix = np.array([[1, 0, 0, 0], [0, 1, 0, 0]], dtype=float)
        measurement = np.array([x_mm, y_mm], dtype=float)
        innovation = measurement - observation_matrix @ self.state
        innovation_covariance = (
            observation_matrix @ self.covariance @ observation_matrix.T
            + self.measurement_noise
        )
        gain = self.covariance @ observation_matrix.T @ np.linalg.inv(innovation_covariance)
        self.state = self.state + gain @ innovation
        identity = np.eye(4)
        self.covariance = (identity - gain @ observation_matrix) @ self.covariance
        return self.state.copy(), self.covariance.copy()
