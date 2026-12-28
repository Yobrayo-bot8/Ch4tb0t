from collections import Counter
import re
from database import ResearchDB
STOP=set("the and for that with this from into have has was were are not but you your they their about then than them when what which who how why can may will should".split())
def analyze(db:ResearchDB,pid:int):
    findings=db.rows("SELECT f.*,s.title source_title,s.url FROM findings f LEFT JOIN sources s ON s.id=f.source_id WHERE f.project_id=? ORDER BY f.id",(pid,))
    tokens=Counter(w for f in findings for w in re.findall(r"[a-zA-Z]{4,}",(f["claim"]+" "+f["detail"]).lower()) if w not in STOP)
    flags=[]
    for i,a in enumerate(findings):
        wa=set(re.findall(r"[a-zA-Z]{4,}",a["claim"].lower()))-STOP
        for b in findings[i+1:]:
            wb=set(re.findall(r"[a-zA-Z]{4,}",b["claim"].lower()))-STOP
            overlap=len(wa&wb)/max(1,len(wa|wb))
            if overlap>.45 and ((" not " in " "+a["claim"].lower()+" ") != (" not " in " "+b["claim"].lower()+" ")):
                flags.append({"finding_a":a["id"],"finding_b":b["id"],"reason":"Similar wording with differing negation; manual review required"})
    return {"finding_count":len(findings),"source_count":db.row("SELECT COUNT(*) n FROM sources WHERE project_id=? AND status='processed'",(pid,))["n"],"frequent_terms":tokens.most_common(15),"review_flags":flags,"findings":findings}
