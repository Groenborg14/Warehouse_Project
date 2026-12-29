import sqlite3 
import pandas as pd
from pathlib import Path



class DatabaseManager:

    def __init__(self, db_path, schema_path):
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)

        #ensure the database file exists
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        self.initialize_database()


    def get_connection(self):
        connection = sqlite3.connect(self.db_path)
        connection.execute("PRAGMA foreign_keys = ON;")

        connection.row_factory = sqlite3.Row
        return connection

    

    def initialize_database(self):
        schema_sql = self.schema_path.read_text(encoding='utf-8')

        with self.get_connection() as conn:
            conn.executescript(schema_sql)



    def get_products(self):
        with self.get_connection() as conn:
            rows = conn.execute("SELECT * FROM products").fetchall()
            return [dict(row) for row in rows]


    def save_product(self, ware_id, weight_kg, picks_per_month, height_cm, width_cm, length_cm):
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO products (ware_id, weight_kg, picks_per_month, length_cm, width_cm, height_cm)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(ware_id) 
                DO UPDATE SET weight_kg=excluded.weight_kg, picks_per_month=excluded.picks_per_month, length_cm=excluded.length_cm, width_cm=excluded.width_cm, height_cm=excluded.height_cm
                """,
                (ware_id, weight_kg, picks_per_month, length_cm, width_cm, height_cm)
            )

    def clear_products(self):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM products")

    def delete_product(self, ware_id):
        with self.get_connection() as conn:
            conn.execute("DELETE FROM products WHERE ware_id = ?", (ware_id,))

    def save_shelf(self, shelf_id, x, y, width, height, rotation=0):
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO shelves (shelf_id, x, y, width, height, rotation)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(shelf_id)
                DO UPDATE SET x=excluded.x, y=excluded.y, width=excluded.width,
                    height=excluded.height, rotation=excluded.rotation
                """,
                (shelf_id, x, y, width, height, rotation)
            )

    def save_location(self, location_id, shelf_id, position, distance, warehouse_id, max_weight_kg=None):
        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO locations (location_id, shelf_id, position, distance, warehouse_id, max_weight_kg)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(location_id)
                DO UPDATE SET shelf_id=excluded.shelf_id, position=excluded.position,
                    distance=excluded.distance, warehouse_id=excluded.warehouse_id,
                    max_weight_kg=excluded.max_weight_kg
                """,
                (location_id, shelf_id, position, distance, warehouse_id, max_weight_kg)
            )

    def get_locations(self):
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT locations.* FROM locations
                JOIN shelves ON shelves.shelf_id = locations.shelf_id
                ORDER BY shelves.y, shelves.x, locations.position
                """
            ).fetchall()
            return [dict(row) for row in rows]

    def save_optimization_run(self, result, alpha, beta):
        with self.get_connection() as conn:
            cursor = conn.execute(
                "INSERT INTO optimization_runs (alpha, beta, total_cost) VALUES (?, ?, ?)",
                (alpha, beta, result.total_cost)
            )
            run_id = cursor.lastrowid
            conn.executemany(
                """
                INSERT INTO recommended_assignments (run_id, ware_id, location_id, assignment_cost)
                VALUES (?, ?, ?, ?)
                """,
                [(run_id, row.ware_id, row.location, row.cost)
                 for row in result.assignments.itertuples()]
            )
            return run_id

    def get_optimization_run(self, run_id):
        with self.get_connection() as conn:
            run = conn.execute(
                "SELECT * FROM optimization_runs WHERE run_id = ?", (run_id,)
            ).fetchone()
            if run is None:
                return None
            assignments = pd.read_sql_query(
                """
                SELECT ware_id, location_id AS location, assignment_cost AS cost
                FROM recommended_assignments WHERE run_id = ?
                """,
                conn, params=(run_id,)
            )
            return dict(run), assignments

    

    