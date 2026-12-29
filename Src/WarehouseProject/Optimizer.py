from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment


@dataclass(frozen=True)
class OptimizationResult:
    assignments: pd.DataFrame # ware_id, location, cost
    total_cost: float


def normalize_values(values):
    values = np.asarray(values, dtype=np.float64)
    spread = values.max() - values.min()
    if spread == 0:
        return np.zeros(len(values))
    return (values - values.min()) / spread


def build_cost_matrix(products, locations, alpha, beta):
    w_c = normalize_values(products["weight_kg"])
    p_c = normalize_values(products["picks_per_month"])
    D_l = normalize_values(locations["distance"])
    R_l = normalize_values(np.arange(len(locations)))

    weight_part = np.abs(R_l[None, :] - (1 - w_c[:, None]))
    picks_part = p_c[:, None] * D_l[None, :]
    return alpha * weight_part + beta * picks_part

def optimize(products, locations, alpha=0.6, beta=0.4):
    if products.empty or locations.empty:
        raise ValueError("Add at least one product and one location.")
    if products[["weight_kg", "picks_per_month"]].isna().any().any():
        raise ValueError("Every product needs a weight and picks per month.")
    if len(products) > len(locations):
        raise ValueError("There are more products than locations.")

    cost = build_cost_matrix(products, locations, alpha, beta)
    rows, cols = linear_sum_assignment(cost)

    assignments = pd.DataFrame({
        "ware_id": products["ware_id"].to_numpy()[rows],
        "location": locations["location_id"].to_numpy()[cols],
        "cost": cost[rows, cols],
    })
    return OptimizationResult(assignments, float(cost[rows, cols].sum()))