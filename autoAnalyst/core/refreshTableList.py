import pandas as pd
import pyodbc
import warnings
warnings.filterwarnings('ignore')
import json
from apscheduler.schedulers.blocking import BlockingScheduler

SCHEDULER = BlockingScheduler()

def connectClientDB():
    with open('config.json', 'r') as file:
        config = json.load(file)

    connection_string = (
        f"Driver={config['driver']};"
        f"Server=tcp:{config['client_server']},{config['client_db_port']};"
        f"Database={config['client_db']};"
        f"Uid={config['client_db_username']};"
        f"Pwd={config['client_db_password']};"
        f"Encrypt=yes;"
        f"TrustServerCertificate=yes;"
        f"Connection Timeout=30;"
    )
    try:
        conn = pyodbc.connect(connection_string)
        print("Connection to client database successful!")
        return conn
    except Exception as e:
        print("Couldnt connect to database: ",e)
        return None

def get_column_and_table_list():
    conn = connectClientDB()
    if conn is None:
        print("Skipping table scan due to failed database connection.")
        return

    try:
        query = """
        SELECT TABLE_SCHEMA, TABLE_NAME
        FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE'
        """
        tables_df = pd.read_sql(query, conn) # type: ignore

        columnsPerTable = {}
        for i in tables_df.TABLE_NAME:
            try:
                tabs = pd.read_sql_query(f'SELECT TOP 1 * FROM [{i}]', conn) #type: ignore
                columnsPerTable[i] = tabs.columns.tolist()
            except Exception as e:
                print(f"Error reading table {i}: {e}")
                columnsPerTable[i] = ["Error reading table"]

        with open('columnsPerTable.json', 'w') as file:
            json.dump(columnsPerTable, file, indent=4)

        print("Column information saved successfully.")

    except Exception as e:
        print(f"Error processing table list: {e}")
    finally:
        conn.close()

# def dailyScheduler():
#     SCHEDULER.add_job(get_column_and_table_list, 'interval', days=1, max_instances=1)
#     SCHEDULER.start()
#     print("Daily scheduler started.")


# if __name__ == '__main__':
#     get_column_and_table_list()