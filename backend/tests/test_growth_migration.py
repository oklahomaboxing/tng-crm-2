import importlib.util
from pathlib import Path
import unittest
from sqlalchemy import create_engine, text, inspect
from alembic.migration import MigrationContext
from alembic.operations import Operations


class GrowthMigrationTests(unittest.TestCase):
    def test_upgrade_and_downgrade_preserve_existing_user_data(self):
        # Importing the module models registers the users FK target but creates no operational schema.
        from app import models
        from app.social_growth.models import GROWTH_TABLES

        path = (
            Path(__file__).resolve().parents[1]
            / "alembic/versions/f3a910b82c44_add_social_growth_foundation.py"
        )
        spec = importlib.util.spec_from_file_location("growth_revision", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        engine = create_engine("sqlite://")
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"))
            conn.execute(text("INSERT INTO users VALUES (1, 'Preserved')"))
            conn.execute(text("CREATE TABLE members (id INTEGER PRIMARY KEY)"))
            with Operations.context(MigrationContext.configure(conn)):
                module.upgrade()
                self.assertTrue(
                    all(
                        t.name in inspect(conn).get_table_names() for t in GROWTH_TABLES
                    )
                )
                nutrition_path = (
                    path.parent / "b8c41d6e092a_add_nexgen_shopping_lists.py"
                )
                spec2 = importlib.util.spec_from_file_location(
                    "nutrition_revision", nutrition_path
                )
                nutrition = importlib.util.module_from_spec(spec2)
                spec2.loader.exec_module(nutrition)
                nutrition.upgrade()
                self.assertIn("nexgen_shopping_lists", inspect(conn).get_table_names())
                nutrition.downgrade()
                module.downgrade()
                self.assertEqual(
                    sorted(inspect(conn).get_table_names()), ["members", "users"]
                )
            self.assertEqual(
                conn.execute(text("SELECT name FROM users")).scalar(), "Preserved"
            )
        engine.dispose()
