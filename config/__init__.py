# Use the pure-Python PyMySQL driver for MySQL when mysqlclient isn't installed
# (Vercel and Windows can't easily build mysqlclient). Must run before Django loads the MySQL backend.
try:
    import MySQLdb  # noqa: F401  (mysqlclient)
except ImportError:
    try:
        import pymysql

        pymysql.version_info = (2, 2, 1, "final", 0)  # satisfy Django's mysqlclient version check
        pymysql.install_as_MySQLdb()
    except ImportError:
        pass
