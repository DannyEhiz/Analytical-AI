from flask import Flask, jsonify, render_template
from flask_cors import CORS
from apscheduler.schedulers.background import BackgroundScheduler
import pandas as pd
import json
from autoAnalyst.core.engine import connectClientDB
from converseAnalyst.api.converseAPI import converseAnalyst 
from autoAnalyst.api.aiAnalystAPI import expertAnalyst 

app = Flask(__name__)
app.register_blueprint(converseAnalyst) 
app.register_blueprint(expertAnalyst)

CORS(app)

def appNameRefresh():
    conn = connectClientDB()
    sql = """
        SELECT DISTINCT(app_name)
        FROM agent_system_metrics
        WHERE timestamp >= DATEADD(DAY, -6, GETDATE());
    """
    df = pd.read_sql_query(sql, conn) # type: ignore
    names = df["app_name"].dropna().tolist()
    with open("app_names.json", "w") as f:
        json.dump(names, f)
    print(f"[apps] refreshed {len(names)} names")


@app.get("/app_names")
def get_apps():
    try:
        with open("app_names.json", "r") as f:
            names = json.load(f)
    except FileNotFoundError:
        names = []
    return jsonify(names)


@app.get("/auto_analyst")
def get_auto_analyst():
    return render_template('autoAnalystTemplate.html')


@app.get("/converse_analyst")
def get_converse_analyst():
    return render_template('converseTemplate.html')


@app.get("/all_endpoints")
def list_endpoints():
    ends = []
    for rule in app.url_map.iter_rules():
        ends.append((f"Endpoint: {rule.endpoint}, URL: {rule.rule}"))
    return jsonify(ends)


@app.get("/start_schedulers")
def scheduleAppNameRefresh():
    appNameRefresh()
    sched = BackgroundScheduler(daemon=True)
    sched.add_job(lambda: appNameRefresh(), "interval", hours=5, max_instances=1, coalesce=True)
    sched.start()
    app.extensions["apscheduler"] = sched
    return "Application name refresh has started successfully. Go back to home screen"


if __name__ == "__main__":
    appNameRefresh()          
    # scheduleAppNameRefresh()    
    app.run(debug=True, port=5500)
