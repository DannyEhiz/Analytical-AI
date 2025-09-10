from pydantic import BaseModel, ValidationError, Field, field_validator, model_validator
from typing import Optional, List, Dict, Literal

ReviewType = Literal["Executive", "Technical", "Operational", "Analytical"]
EngineType = Literal["Descriptive", "Diagnostic", "Predictive", "Prescriptive"]
PresetKey = Literal[
    "ceo_brief","exec_risk_radar","board_snapshot","ops_standups","sre_triage","capacity_watch",
    "on_call_pager","eng_deep_dive","perf_tuning_kit","forecast_and_plan","analyst_story",
    "trend_what_if","rca_report","optimization_playbook"
]



presets = {
    "ceo_brief":         {"tag":"CEO Brief",          "review_type":"Executive",  "engine_modes":["Descriptive","Prescriptive"]},
    "exec_risk_radar":   {"tag":"Exec Risk Radar",    "review_type":"Executive",  "engine_modes":["Diagnostic","Prescriptive"]},
    "board_snapshot":    {"tag":"Board Snapshot",     "review_type":"Executive",  "engine_modes":["Descriptive"]},
    "ops_standups":      {"tag":"Ops Standup",        "review_type":"Operational","engine_modes":["Descriptive","Prescriptive"]},
    "sre_triage":        {"tag":"SRE Triage",         "review_type":"Operational","engine_modes":["Diagnostic","Prescriptive"]},
    "capacity_watch":    {"tag":"Capacity Watch",     "review_type":"Operational","engine_modes":["Predictive","Prescriptive"]},
    "on_call_pager":     {"tag":"On-call Pager",      "review_type":"Operational","engine_modes":["Diagnostic"]},
    "eng_deep_dive":     {"tag":"Eng Deep Dive",      "review_type":"Technical",  "engine_modes":["Descriptive","Diagnostic","Predictive"]},
    "perf_tuning_kit":   {"tag":"Perf Tuning Kit",    "review_type":"Technical",  "engine_modes":["Diagnostic","Prescriptive"]},
    "forecast_and_plan": {"tag":"Forecast & Plan",    "review_type":"Technical",  "engine_modes":["Predictive","Prescriptive"]},
    "analyst_story":     {"tag":"Analyst Story",      "review_type":"Analytical", "engine_modes":["Descriptive","Diagnostic"]},
    "trend_what_if":     {"tag":"Trend + What-if",    "review_type":"Analytical", "engine_modes":["Descriptive","Predictive"]},
    "rca_report":        {"tag":"RCA Report",         "review_type":"Analytical", "engine_modes":["Diagnostic"]},
    "optimization_playbook":{"tag":"Optimization Playbook","review_type":"Analytical","engine_modes":["Prescriptive"]},
}


class Reception(BaseModel):
    app_name: list
    engine_types: Optional[List[EngineType]] = Field(default=None, min_length=1)
    review_type: Optional[ReviewType] = None
    time_unit: int = Field(default=1, ge=1) # ge means input must be greater than or equal to 1
    time_frame: Literal["day","hour","minute"]
    preset: Optional[PresetKey] = None

    # Optional: normalize casing if you accept loose input
    @field_validator("review_type", mode="before")
    @classmethod
    def norm_review(cls, v):
        return None if v is None else str(v).title()

    @field_validator("engine_types", mode="before")
    @classmethod
    def norm_engines(cls, v):
        if v is None: return None
        return list(dict.fromkeys([str(x).title() for x in v]))  # dedupe + title-case
    
    @field_validator("preset", mode="before")
    @classmethod
    def norm_preset(cls, v):
        return None if v is None else str(v).lower()
    
    @model_validator(mode="after")
    def xor_inputs(self):
        has_preset   = self.preset is not None
        has_explicit = (self.review_type is not None) and (self.engine_types is not None)

        # exactly one of them must be true (XOR)
        if has_preset ^ has_explicit:
            return self

        raise ValueError(
            "Send either 'preset' OR both 'review_type' AND 'engine_types' (but not both)."
        )