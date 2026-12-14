"""Original v1 policy, retained only for controlled evaluation."""
from engine import mastery
from collections import Counter
def recommend_v1(k,history):
    """History newest first. Diagnostic is separate from practice eligibility."""
    diagnostic_count=sum(a['mode']=='diagnostic' for a in history)
    if diagnostic_count<len(k.diagnostic): return k.diagnostic[diagnostic_count],f'Diagnostic question {diagnostic_count+1} of {len(k.diagnostic)}; establishes initial evidence.', 'diagnostic'
    states={c:mastery(history,c) for c in k.concepts}
    eligible=[c for c,v in k.concepts.items() if all(states[p]['state']=='Mastered' for p in v['prereqs'])]
    last=next(iter(history),None)
    def priority(c):
        s=states[c];return (s['state']=='Mastered', 0 if last and not last['correct'] and last['concept']==c else 1, s['score'] if s['score'] is not None else -1,c)
    c=min(eligible,key=priority)
    state=states[c]; target=1 if state['state'] in ('Unassessed','Struggling') else 2 if state['state']=='Developing' else 3
    counts=Counter(a['question'] for a in history)
    recency={q:next((i for i,a in enumerate(history) if a['question']==q),len(history)+1) for q in k.questions}
    candidates=[q for q,v in k.questions.items() if v['concept']==c]
    q=min(candidates,key=lambda q:(abs(k.questions[q]['difficulty']-target),counts[q],-recency[q],q))
    if last and last['question']==q and len(candidates)>1:
        q=min([x for x in candidates if x!=q],key=lambda q:(abs(k.questions[q]['difficulty']-target),counts[q],-recency[q],q))
    score='no answers yet' if state['score'] is None else f"{state['score']:.0f}% across {state['attempts']} recent attempt(s)"
    reason=f"{k.concepts[c]['name']}: {state['state']} ({score}). All direct prerequisites are mastered or none are defined. Target difficulty {target}; available question difficulty {k.questions[q]['difficulty']}."
    if last and last['concept']==c and not last['correct']: reason+=' Revisiting the most recent incorrect concept.'
    return q,reason,'practice'
