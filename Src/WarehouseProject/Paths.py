from pathlib import Path

# Root directories
PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parents[1]

# Application directories
APPLICATION_DIR = PACKAGE_ROOT / "Application"
DATABASE_DIR = PACKAGE_ROOT / "Database"
DATA_DIR = PACKAGE_ROOT / "Data"

# User interface resources
THEME_DIR = APPLICATION_DIR / "Theme"
ICONS_DIR = THEME_DIR / "Icons"
STYLE_PATH = THEME_DIR / "Style.qss"

# Test directories
TEST_DIR = PROJECT_ROOT / "Tests"
TEST_DATA_DIR = TEST_DIR / "TestData" / "GenData"

# Database files
DATABASE_PATH = DATA_DIR / "warehouse.db"
SCHEMA_PATH = DATABASE_DIR / "Tables.sql"

# CSV files
ASSIGNMENTS_PATH = TEST_DATA_DIR / "assignments.csv"
PRODUCTS_PATH = TEST_DATA_DIR / "test_wares.csv"
WAREHOUSE_LAYOUT_PATH = TEST_DATA_DIR / "warehouse_data_v2.csv"
TOTAL_COST_PATH = TEST_DATA_DIR / "total_cost_data.csv"