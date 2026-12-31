import yaml
from .json_parser import _flatten

def _values(data):
    return _flatten(yaml.safe_load(data.decode("utf-8"))) if data is not None else {}

def analyze(before, after):
    old=_values(before); new=_values(after); a=set(old); b=set(new)
    return {"added":len(b-a),"removed":len(a-b),"modified":sum(old[k]!=new[k] for k in a&b),"diagnostics":[]}
