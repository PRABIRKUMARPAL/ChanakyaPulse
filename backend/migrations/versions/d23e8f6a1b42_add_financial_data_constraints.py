from alembic import op


revision = "d23e8f6a1b42"
down_revision = "c19d4e7a2b61"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("portfolios") as batch_op:
        batch_op.create_check_constraint(
            "ck_portfolios_shares_positive",
            "shares > 0",
        )
        batch_op.create_check_constraint(
            "ck_portfolios_avg_price_nonnegative",
            "avg_price >= 0",
        )
        batch_op.create_check_constraint(
            "ck_portfolios_total_invested_nonnegative",
            "total_invested >= 0",
        )

    with op.batch_alter_table("transactions") as batch_op:
        batch_op.create_check_constraint(
            "ck_transactions_shares_positive",
            "shares > 0",
        )
        batch_op.create_check_constraint(
            "ck_transactions_price_positive",
            "price > 0",
        )
        batch_op.create_check_constraint(
            "ck_transactions_total_amount_positive",
            "total_amount > 0",
        )
        batch_op.create_check_constraint(
            "ck_transactions_type_valid",
            "transaction_type IN ('buy', 'sell')",
        )

    with op.batch_alter_table("watchlists") as batch_op:
        batch_op.create_check_constraint(
            "ck_watchlists_alert_price_nonnegative",
            "alert_price IS NULL OR alert_price >= 0",
        )


def downgrade() -> None:
    with op.batch_alter_table("watchlists") as batch_op:
        batch_op.drop_constraint(
            "ck_watchlists_alert_price_nonnegative",
            type_="check",
        )

    with op.batch_alter_table("transactions") as batch_op:
        batch_op.drop_constraint(
            "ck_transactions_type_valid",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_transactions_total_amount_positive",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_transactions_price_positive",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_transactions_shares_positive",
            type_="check",
        )

    with op.batch_alter_table("portfolios") as batch_op:
        batch_op.drop_constraint(
            "ck_portfolios_total_invested_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_portfolios_avg_price_nonnegative",
            type_="check",
        )
        batch_op.drop_constraint(
            "ck_portfolios_shares_positive",
            type_="check",
        )
