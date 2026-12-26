from alembic import op

revision = "c19d4e7a2b61"
down_revision = "0a375698a00e"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "uq_portfolios_user_symbol",
        "portfolios",
        ["user_id", "symbol"],
        unique=True,
        if_not_exists=True,
    )

    op.create_index(
        "ix_transactions_user_date",
        "transactions",
        ["user_id", "transaction_date"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_transactions_user_date",
        table_name="transactions",
    )

    op.drop_index(
        "uq_portfolios_user_symbol",
        table_name="portfolios",
    )
