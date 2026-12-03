"""MySQL backend that also works on TiDB (TiDB Cloud Starter).

Django's MySQL backend adds a foreign-key column and its constraint in ONE statement
(`ALTER TABLE … ADD COLUMN x_id …, ADD CONSTRAINT … FOREIGN KEY (x_id) …`). TiDB rejects that
with "Key column 'x_id' doesn't exist in table". Here the constraint is added in a separate
statement right after the column, which works on both MySQL and TiDB.
"""
from django.db.backends.mysql import base
from django.db.backends.mysql.schema import DatabaseSchemaEditor as MySQLSchemaEditor


class DatabaseSchemaEditor(MySQLSchemaEditor):
    sql_create_column_inline_fk = None  # → Django defers the FK to its own ALTER TABLE


class DatabaseWrapper(base.DatabaseWrapper):
    SchemaEditorClass = DatabaseSchemaEditor
