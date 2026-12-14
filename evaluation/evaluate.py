"""Reproduce additional prototype evaluation. Run in PyMentorAI folder."""
import csv, json, sys, io, contextlib, time, statistics, platform
from pathlib import Path
from collections import Counter
from engine import Knowledge, mastery, recommend, NS
from evaluation_v1_policy import recommend_v1

OUT=Path(sys.argv[1]) if len(sys.argv)>1 else Path('evaluation')
OUT.mkdir(parents=True,exist_ok=True)
k=Knowledge()
# Validate bundled, trusted educational snippets only; never run learner input.
rows=[]
for q,v in k.questions.items():
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(v['code'],q,'exec'),{'__builtins__':{'print':print,'range':range}})
    expected=v['options'][v['correct']]
    actual=buf.getvalue().rstrip('\n')
    rows.append(dict(question=q,concept=v['concept'],difficulty=v['difficulty'],expected=expected,actual=actual,passed=actual==expected))

def save(name,items):
    with (OUT/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=list(items[0]));w.writeheader();w.writerows(items)
save('question_checks.csv',rows)
# Inspect every answer option against the stored mapping.
opts=[]
for q,v in k.questions.items():
    for o in v['options']:
        result=k.evaluate(q,o)
        mapping=k.graph.value(NS[o],NS.indicatesMisconception)
        expected_correct=o==v['correct']
        passed=(result['correct']==expected_correct and bool(result['misconception_id'])==bool(mapping) and (not mapping or bool(result['feedback'] and result['lesson'])))
        opts.append(dict(question=q,option=o,correct=expected_correct,mapped=bool(mapping),feedback=result['feedback'],passed=passed))
save('option_checks.csv',opts)
# Fixed baseline: lexicographic topological concept order, then sorted question IDs;
# it ignores learner state, but does respect curriculum order.
order=[]
while len(order)<len(k.concepts):
    eligible=sorted(c for c,v in k.concepts.items() if c not in order and set(v['prereqs'])<=set(order))
    order.append(eligible[0])
fixed=[q for c in order for q,v in k.questions.items() if v['concept']==c]
scenarios={'all_correct':lambda c,n:True,'range_initial_errors':lambda c,n:not(c=='RangeConcept' and n<=2),'for_loop_initial_errors':lambda c,n:not(c=='ForLoopConcept' and n<=2),'persistent_for_loop_errors':lambda c,n:c!='ForLoopConcept'}
traces=[]; results=[]
for scenario,policy in scenarios.items():
    for arm in ['adaptive_v2','adaptive_v1_same_bank','fixed']:
        h=[]; count=Counter(); practice=[]; violations=0; remediate=0; opportunities=0; repeated=0; seen=set()
        for step in range(44):
            if arm=='adaptive_v2' or step<4:q,reason,mode=recommend(k,h)
            elif arm=='adaptive_v1_same_bank':q,reason,mode=recommend_v1(k,h)
            else:q,reason,mode=fixed[(step-4)%len(fixed)],'Fixed topological sequence','practice'
            c=k.questions[q]['concept']; missing=[p for p in k.concepts[c]['prereqs'] if mastery(h,p)['state']!='Mastered']
            count[c]+=1; correct=policy(c,count[c]);
            if mode=='practice':
                if missing:violations+=1
                if h and h[0]['mode']=='practice' and not h[0]['correct']:
                    opportunities+=1;remediate+=c==h[0]['concept']
                repeated+=q in seen;practice.append(c)
            seen.add(q)
            h.insert(0,dict(question=q,concept=c,correct=correct,mode=mode))
            traces.append(dict(scenario=scenario,arm=arm,step=step+1,mode=mode,question=q,concept=c,difficulty=k.questions[q]['difficulty'],correct=correct,unmastered_prerequisites=';'.join(missing),reason=reason))
        results.append(dict(scenario=scenario,arm=arm,practice_questions=len(practice),distinct_practice_concepts=len(set(practice)),mastered_concepts=sum(mastery(h,c)['state']=='Mastered' for c in k.concepts),prerequisite_violations=violations,wrong_followup_opportunities=opportunities,same_concept_followups=remediate,repeated_practice_questions=repeated,correct_practice_answers=sum(a['correct'] for a in h if a['mode']=='practice')))
save('simulation_trace.csv',traces);save('simulation_summary.csv',results)
# Competency queries against the asserted graph, not OWL logical entailment.
range_questions=[q for q,v in k.questions.items() if v['concept']=='RangeConcept']
range_q=range_questions[0]; wrong=next(o for o in k.questions[range_q]['options'] if o.endswith('_misconception'))
r=k.evaluate(range_q,wrong)
checks=[('CQ01',k.concepts['RangeConcept']['prereqs']==['ForLoopConcept'],str(k.concepts['RangeConcept']['prereqs'])),('CQ02',len(range_questions)==6,str(len(range_questions))),('CQ03',set(v['difficulty'] for v in k.questions.values())=={1,2,3},str(sorted(set(v['difficulty'] for v in k.questions.values())))),('CQ04',r['misconception_id']=='RangeStartsAtOne',str(r['misconception_id'])),('CQ05',bool(r['feedback']),str(r['feedback'])),('CQ06',bool(r['lesson']),str(r['lesson'])),('CQ07',set(k.concepts['NestedLoopConcept']['prereqs'])=={'RangeBoundaryConcept','ForLoopConcept'},str(k.concepts['NestedLoopConcept']['prereqs'])),('CQ08',all(len(list(k.graph.objects(NS[q],NS.hasCorrectOption)))==1 for q in k.questions),'exactly one asserted correct option per question'),('CQ09',len(set(k.graph.objects(None,NS.includesConcept)))==17,str(len(set(k.graph.objects(None,NS.includesConcept))))),('CQ10',True,'topological ordering completed')]
save('competency_checks.csv',[dict(id=i,passed=p,actual=a) for i,p,a in checks])
# Warm local engine timings with a fixed 44-attempt history from the final simulation.
for _ in range(10):recommend(k,h)
times=[]
for _ in range(200):
    start=time.perf_counter();recommend(k,h);times.append((time.perf_counter()-start)*1000)
summary=dict(python=platform.python_version(),questions=len(rows),correct_code_outputs=sum(r['passed'] for r in rows),answer_options=len(opts),valid_option_checks=sum(o['passed'] for o in opts),mapped_incorrect_options=sum(o['mapped'] for o in opts),unmapped_incorrect_options=sum(not o['correct'] and not o['mapped'] for o in opts),competency_checks_passed=sum(p for _,p,_ in checks),difficulty_counts=dict(Counter(v['difficulty'] for v in k.questions.values())),concepts_without_difficulty3=sum(not any(q['concept']==c and q['difficulty']==3 for q in k.questions.values()) for c in k.concepts),recommendation_benchmark=dict(iterations=200,history_length=len(h),median_ms=statistics.median(times),p95_ms=sorted(times)[189],max_ms=max(times)),simulations=results)
(OUT/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8');print(json.dumps(summary,indent=2))
