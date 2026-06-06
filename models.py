from pydantic import BaseModel

class CADFile(BaseModel):
    file_name: str
    thickness_mm: float
    material: str

class Rule(BaseModel):
    rule_name: str
    rule_type: str
    threshold_value: float
    severity: str   # High / Medium / Low