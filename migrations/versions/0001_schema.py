import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "assets",
        sa.Column("id", sa.String(120), primary_key=True),
        sa.Column("symbol", sa.String(32), nullable=False),
        sa.Column("mode", sa.String(10), nullable=False),
        sa.Column("provenance", sa.JSON(), nullable=False),
    )
    op.create_index("ix_assets_mode", "assets", ["mode"])
    op.create_table(
        "quotes",
        sa.Column("asset_id", sa.String(120), sa.ForeignKey("assets.id"), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
        *(
            sa.Column(key, sa.Float(), nullable=False)
            for key in ("open", "high", "low", "close", "volume")
        ),
    )
    op.create_table(
        "experiments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("asset_id", sa.String(120), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("created_at", sa.String(40), nullable=False),
        sa.Column("parameters", sa.JSON(), nullable=False),
    )
    op.create_index("ix_experiments_asset_id", "experiments", ["asset_id"])
    op.create_table(
        "results",
        sa.Column(
            "experiment_id", sa.String(36), sa.ForeignKey("experiments.id"), primary_key=True
        ),
        sa.Column("payload", sa.JSON(), nullable=False),
    )


def downgrade():
    for table in ("results", "experiments", "quotes", "assets"):
        op.drop_table(table)
