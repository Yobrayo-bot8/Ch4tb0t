from datetime import datetime
from publisher import OUT
def cleanup(older_than_hours=24):
    OUT.mkdir(exist_ok=True); cutoff=datetime.now().timestamp()-older_than_hours*3600; removed=[]
    for path in OUT.iterdir():
        if path.is_file() and path.stat().st_mtime<cutoff:
            path.unlink(); removed.append(str(path))
    return removed
