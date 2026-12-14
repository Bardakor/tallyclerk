from alembic import context

from tallyclerk.customer.data import customer
from tallyclerk.db import engine
from tallyclerk.runs import clerk

with engine().connect() as connection:
    context.configure(connection, target_metadata=[customer, clerk])
    with context.begin_transaction():
        context.run_migrations()
