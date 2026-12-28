"""Transparent pre-drafting gate. Metrics are triage, never proof of factual completeness."""
def assess(db,pid,plan):
 sources=db.rows("SELECT source_type,status FROM sources WHERE project_id=?",(pid,))
 processed=[s for s in sources if s["status"]=="processed" and s["source_type"] not in {"user_screenshot", "user_manuscript"}]
 types=sorted({s["source_type"] for s in processed})
 findings=db.rows("SELECT id,claim,detail FROM findings WHERE project_id=?",(pid,))
 from research_plan import completeness_report
 coverage=completeness_report(plan,findings,len(processed))
 questions=coverage["question_count"]
 unanswered=len(coverage["questions_without_matches"])
 checks={"at_least_five_processed_sources":len(processed)>=5,
         "at_least_two_source_types":len(types)>=2,
         "every_planned_question_has_candidate_matches":questions>0 and unanswered==0}
 return {"candidate_ready":all(checks.values()),"checks":checks,"processed_sources":len(processed),
         "source_types":types,"unanswered_question_count":unanswered,
         "warning":"Automated checks are heuristic. A person must inspect source quality, dates, citations, conflicts and visual evidence before approving drafting."}
