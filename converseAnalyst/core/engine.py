import sys 
import os
sys.path.append(os.path.abspath('.'))
import json
import warnings 
warnings.filterwarnings('ignore')
from functools import lru_cache
import pandas as pd
from waitress import serve
from datetime import datetime, timedelta
from core.logger import setup_logger
import pyodbc
from cachetools import TTLCache, cached
from typing import Tuple

logger = setup_logger('autoAnalyst')
with open('core/dbConfig.json', 'r') as file:
    configs = json.load(file)

cache = TTLCache(maxsize=100, ttl=86400)
@cached(cache)
def connectClientDB():
    conn_str = (
        f"DRIVER={{{configs['driver']}}};"          # -> {ODBC Driver 18 for SQL Server}
        f"SERVER={configs['server']},{configs['port']};"
        f"DATABASE={configs['client_db']};"
        f"UID={configs['dbUsername']};"
        f"PWD={configs['dbPassword']};"
        "Encrypt=yes;"
        "TrustServerCertificate=yes;"
        "Connection Timeout=30;"
    )
    try:
        conn = pyodbc.connect(conn_str)
        print("Connection to client database successful!")
        return conn
    except pyodbc.Error as e:
        print("ODBC error:", e.args)
        return None
    

def timeFrameConverter(time_unit: int, timeframe: str) -> str:
    """
    Convert a relative time (e.g., 7,'day') to an absolute timestamp string.
    timeframe {'day','hour','minute'}
    """
    if timeframe not in {"day", "hour", "minute"}:
        logger.info(f"Invalid timeframe='{timeframe}'. timeframe must be one of ['day','hour','minute']")
        raise ValueError("timeframe must be one of ['day','hour','minute']")
    now = datetime.now()
    delta = {"day": timedelta(days=time_unit),
             "hour": timedelta(hours=time_unit),
             "minute": timedelta(minutes=time_unit)}[timeframe]
    past_time = now - delta
    return past_time.strftime("%Y-%m-%d %H:%M:%S")


def downSizeData(length: int) -> str | None:
    if length > 0 and length <= 60:
        return '1Min'
    if length > 60 and length <= 120:
        return '4Min'
    if length > 120 and length <= 180:
        return '5Min'
    if length > 180 and length <= 240:
        return '6Min'
    if length > 240 and length <= 300:
        return '7Min'
    if length > 300 and length <= 600:
        return '12Min'
    if length > 600 and length <= 1200:
        return '18Min'
    if length > 1200 and length <= 1800:
        return '25Min'
    if length > 1800 and length <= 3000:
        return '35Min'
    if length > 3000 and length <= 6000:
        return '80Min'
    if length > 6000:
        return None


def dbDataCollection(start_time: str, app_names: Tuple[str, ...]) -> pd.DataFrame:
    """
    Fetch minute-aggregated metrics since start_time for the given app_names.
    start_time: 'YYYY-MM-DD HH:MM:SS'
    """
    if not app_names:
        return pd.DataFrame()

    conn = connectClientDB()
    if conn is None:
        return pd.DataFrame()

    placeholders = ",".join(["?"] * len(app_names))  # (?, ?, ?)
    sql = f"""
            SELECT
                CONVERT(varchar(19),
                    DATEADD(MINUTE, DATEDIFF(MINUTE, 0, [timestamp]), 0), 120) AS TimeInterval,
                app_name,                                                      -- categorical column
                AVG(system_cpu_percent)                                      AS cpuUsage,
                AVG(system_mem_alloc) / 1048576                              AS memUsage,   -- bytes -> MB
                SUM(system_net_packets_recv_per_sec)                         AS netPacketReceived,
                SUM(system_net_packets_sent_per_sec)                         AS netPacketSent
            FROM agent_system_metrics
            WHERE [timestamp] >= ?
            AND [timestamp] < GETDATE()
            AND app_name IN ({placeholders})
            GROUP BY
                app_name,   -- group per app
                DATEADD(MINUTE, DATEDIFF(MINUTE, 0, [timestamp]), 0)
            ORDER BY TimeInterval, app_name;
    """

    params = (start_time, *app_names)

    try:
        df = pd.read_sql_query(sql, conn, params=params) # type: ignore
        return df
    except Exception as e:
        print(f"Error fetching data from database: {e}")
        return pd.DataFrame()



def aggregator(df: pd.DataFrame | None, freq: str | None):
    if df is None or df.empty or freq is None:
        return None

    df['TimeInterval'] = pd.to_datetime(df['TimeInterval'])

    out = (
        df.set_index("TimeInterval").groupby("app_name").resample(freq).agg({
            "memUsage": "mean",
            "cpuUsage": "mean",
            "netPacketReceived": "sum",
            "netPacketSent": "sum",
        })
        .reset_index()
    )

    out['TimeInterval'] = out['TimeInterval'].dt.strftime('%Y-%m-%d %H:%M:%S')
    out = out.dropna()
    # return json.dumps(out.to_dict(orient='records'))
    return out


if __name__ == "__main__":
    start = timeFrameConverter(20, 'day')
    df = dbDataCollection(start, tuple(['.NetApi', '.NETCOREAPI']))
    downSizer = downSizeData((len(df)))
    inputData = aggregator(df, downSizer)
    print(inputData)
