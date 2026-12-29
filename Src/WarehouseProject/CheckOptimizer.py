import ast

import pandas as pd

from Optimizer import optimize
from Paths import ASSIGNMENTS_PATH, PRODUCTS_PATH, WAREHOUSE_LAYOUT_PATH

# Temporary: treat old sales as picks, only to compare with the old result.
products = pd.read_csv(PRODUCTS_PATH).rename(columns={"sales_per_month": "picks_per_month"})

layout = pd.read_csv(WAREHOUSE_LAYOUT_PATH)
locations = pd.DataFrame([
    {"location_id": f"{row.identifier}{position}", "distance": distance}
    for row in layout.itertuples()
    for position, distance in enumerate(ast.literal_eval(row.rows))
])

result = optimize(products, locations)
old_total = pd.read_csv(ASSIGNMENTS_PATH)["cost"].sum()
print("New total:", round(result.total_cost, 6))
print("Old total:", round(old_total, 6))