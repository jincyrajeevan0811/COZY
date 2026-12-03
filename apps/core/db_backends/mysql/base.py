"""MySQL backend that also works on TiDB (TiDB Cloud Starter).

TiDB rejects two things Django's MySQL backend does when adding a column to an existing table:

* the column and its foreign key in one statement
  (error 1072 "Key column 'x_id' doesn't exist in table")
* a column with a UNIQUE key in one statement
  (error 8200 "unsupported add column 'x_id' constraint UNIQUE KEY")

Here the column, its unique key and its foreign key are added in separate statements, which works on
both MySQL and TiDB.

MySQL/TiDB can't roll back DDL, so a migration that stopped half-way leaves some of its columns,
indexes and constraints behind. The schema editor therefore skips anything that already exists,
which lets the same migration be re-run safely.
"""
import copy

from django.db.backends.mysql import base
from django.db.backends.mysql.schema import DatabaseSchemaEditor as MySQLSchemaEditor

FK_SUFFIX = "_fk_%(to_table)s_%(to_column)s"


class DatabaseSchemaEditor(MySQLSchemaEditor):
    sql_create_column_inline_fk = None  # → Django adds the FK in its own ALTER TABLE

    # -- introspection helpers ------------------------------------------------------------
    def _columns(self, table):
        with self.connection.cursor() as cursor:
            return {col.name for col in self.connection.introspection.get_table_description(cursor, table)}

    def _constraints(self, table):
        with self.connection.cursor() as cursor:
            return self.connection.introspection.get_constraints(cursor, table)

    def _has_constraint(self, table, column, kind):
        return any(info["columns"] == [column] and info.get(kind) for info in self._constraints(table).values())

    # -- columns ------------------------------------------------------------------------------
    def add_field(self, model, field):
        if field.many_to_many or not field.concrete:
            return super().add_field(model, field)
        table = model._meta.db_table
        if field.column in self._columns(table):
            self._ensure_field_keys(model, field)  # column left by an interrupted earlier run
            return
        if field.unique and not field.primary_key:
            plain = copy.copy(field)
            plain._unique = False
            plain.__dict__["unique"] = False  # `unique` is a cached_property; the copy carries the cached True
            super().add_field(model, plain)
            self.execute(self._create_unique_sql(model, [field]))
        else:
            super().add_field(model, field)

    def _ensure_field_keys(self, model, field):
        table = model._meta.db_table
        if field.unique and not field.primary_key and not self._has_constraint(table, field.column, "unique"):
            self.execute(self._create_unique_sql(model, [field]))
        if (field.remote_field and field.db_constraint and self.connection.features.supports_foreign_keys
                and not self._has_constraint(table, field.column, "foreign_key")):
            self.execute(self._create_fk_sql(model, field, FK_SUFFIX))

    # -- indexes / constraints ----------------------------------------------------------------
    def add_index(self, model, index):
        if index.name in self._constraints(model._meta.db_table):
            return
        super().add_index(model, index)

    def add_constraint(self, model, constraint):
        if constraint.name in self._constraints(model._meta.db_table):
            return
        super().add_constraint(model, constraint)


class DatabaseWrapper(base.DatabaseWrapper):
    SchemaEditorClass = DatabaseSchemaEditor
