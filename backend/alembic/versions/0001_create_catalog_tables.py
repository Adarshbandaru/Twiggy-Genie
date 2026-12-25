"""Create immutable catalog tables: restaurants and dishes.

Revision ID: 0001_create_catalog_tables
Revises: None
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_create_catalog_tables"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "restaurants",
        sa.Column("id", sa.String(length=10), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("city", sa.String(length=100), nullable=False),
        sa.Column("cuisine", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
        sa.Column("rating", sa.Float(), nullable=False),
        sa.Column("open_hours", sa.String(length=20), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False),
        sa.Column("price_band", sa.Integer(), nullable=False),
        sa.CheckConstraint("id ~ '^R[0-9]{3}$'", name="ck_restaurants_id_format"),
        sa.CheckConstraint("price_band >= 1 AND price_band <= 4", name="ck_restaurants_price_band"),
        sa.CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_restaurants_rating"),
    )
    op.create_index("ix_restaurants_city", "restaurants", ["city"])
    op.create_index("ix_restaurants_cuisine", "restaurants", ["cuisine"])
    op.create_index("ix_restaurants_is_open", "restaurants", ["is_open"])
    op.create_index("ix_restaurants_city_cuisine_open", "restaurants", ["city", "cuisine", "is_open"])

    op.create_table(
        "dishes",
        sa.Column("id", sa.String(length=10), primary_key=True, nullable=False),
        sa.Column(
            "restaurant_id",
            sa.String(length=10),
            sa.ForeignKey("restaurants.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("veg_type", sa.String(length=10), nullable=False),
        sa.Column("jain_friendly", sa.Boolean(), nullable=False),
        sa.Column("spice_level", sa.Integer(), nullable=False),
        sa.Column(
            "allergens",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("price", sa.Integer(), nullable=False),
        sa.Column("prep_minutes", sa.Integer(), nullable=False),
        sa.Column("rating", sa.Float(), nullable=False),
        sa.CheckConstraint("id ~ '^D[0-9]{4}$'", name="ck_dishes_id_format"),
        sa.CheckConstraint("veg_type IN ('veg', 'egg', 'nonveg')", name="ck_dishes_veg_type"),
        sa.CheckConstraint("spice_level >= 0 AND spice_level <= 5", name="ck_dishes_spice_level"),
        sa.CheckConstraint("price > 0", name="ck_dishes_price_positive"),
        sa.CheckConstraint("prep_minutes > 0", name="ck_dishes_prep_minutes_positive"),
        sa.CheckConstraint("rating >= 0.0 AND rating <= 5.0", name="ck_dishes_rating"),
    )
    op.create_index("ix_dishes_restaurant_id", "dishes", ["restaurant_id"])
    op.create_index(
        "ix_dishes_restaurant_veg_jain_price",
        "dishes",
        ["restaurant_id", "veg_type", "jain_friendly", "price"],
    )


def downgrade() -> None:
    op.drop_index("ix_dishes_restaurant_veg_jain_price", table_name="dishes")
    op.drop_index("ix_dishes_restaurant_id", table_name="dishes")
    op.drop_table("dishes")
    op.drop_index("ix_restaurants_city_cuisine_open", table_name="restaurants")
    op.drop_index("ix_restaurants_is_open", table_name="restaurants")
    op.drop_index("ix_restaurants_cuisine", table_name="restaurants")
    op.drop_index("ix_restaurants_city", table_name="restaurants")
    op.drop_table("restaurants")
