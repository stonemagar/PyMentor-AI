"""Domain knowledge from OWL and transparent adaptive selection."""
from pathlib import Path
from rdflib import Graph, Namespace, URIRef
import sqlite3
import secrets
from collections import Counter

BASE = Path(__file__).resolve().parent
NS = Namespace('https://example.org/pymentor/ontology#')

def key(node): return str(node).split('#')[-1]

class Knowledge:
    def __init__(self, path=BASE/'PyMentorAI_Ontology.owl'):
        self.graph = Graph().parse(path, format='xml')
        g = self.graph
        self.concepts = {}
        for c in sorted(set(g.subjects(NS.conceptName, None))):
            self.concepts[key(c)] = dict(name=str(g.value(c, NS.conceptName)), description=str(g.value(c, NS.conceptDescription)), prereqs=sorted(key(p) for p in g.objects(c, NS.hasPrerequisite)), lessons=[str(g.value(r,NS.resourceText)) for r in g.objects(c,NS.hasResource)])
        self.questions={}
        for q in sorted(set(g.subjects(NS.questionText,None))):
            opts={key(o):str(g.value(o,NS.optionText)) for o in g.objects(q,NS.hasOption)}
            correct=key(g.value(q,NS.hasCorrectOption)); concept=key(g.value(q,NS.assessesConcept))
            difficulty=int(g.value(g.value(q,NS.hasDifficulty),NS.difficultyScore))
            if concept not in self.concepts or correct not in opts or len(set(opts.values()))!=len(opts) or opts[correct]!=str(g.value(q,NS.correctAnswer)) or difficulty not in (1,2,3): raise ValueError(f'Invalid question {q}')
            self.questions[key(q)] = dict(text=str(g.value(q,NS.questionText)),code=str(g.value(q,NS.codeSnippet)),concept=concept,difficulty=difficulty,options=opts,correct=correct)
        self.diagnostic=[next(q for q,v in self.questions.items() if v['concept']==c) for c in ['IfConcept','ComparisonConcept','ForLoopConcept','WhileConcept']]
        self._validate()
    def _validate(self):
        def visit(c, trail):
            if c in trail or c not in self.concepts: raise ValueError('Invalid prerequisite graph')
            for p in self.concepts[c]['prereqs']: visit(p,trail|{c})
        for c in self.concepts: visit(c,set())
        for c in self.concepts:
            if not any(q['concept']==c for q in self.questions.values()): raise ValueError(f'No questions for {c}')
    def evaluate(self,qid,oid):
        q=self.questions[qid]
        if oid not in q['options']: raise ValueError('Invalid answer option')
        correct=oid==q['correct']; g=self.graph
        m=g.value(NS[oid],NS.indicatesMisconception) if not correct else None
        feedback=None; lesson=None
        if m:
            f=next(g.subjects(NS.addressesMisconception,m),None)
            if f:
                feedback=g.value(f,NS.feedbackText)
                r=g.value(f,NS.recommendsResource)
                if r: lesson=g.value(r,NS.resourceText)
        return dict(correct=correct, expected=q['options'][q['correct']], selected=q['options'][oid], misconception=str(g.value(m,NS.misconceptionDescription)) if m else None, misconception_id=key(m) if m else None, feedback=str(feedback) if feedback else ('Correct. '+self.concepts[q['concept']]['description'] if correct else 'Review the concept and trace each line. This answer has no specific misconception mapping.'), lesson=str(lesson) if lesson else None)

def mastery(history, concept):
    recent=[a for a in history if a['concept']==concept][:5]
    n=len(recent); score=100*sum(a['correct'] for a in recent)/n if n else None
    state='Unassessed' if n<3 else 'Struggling' if score<40 else 'Developing' if score<70 else 'Proficient' if score<90 else 'Mastered'
    return dict(attempts=n,score=score,state=state)

def recommend(k,history):
    """Select an eligible concept with a three-question rotation safeguard."""
    diagnostic_count=sum(a['mode']=='diagnostic' for a in history)
    if diagnostic_count<len(k.diagnostic): return k.diagnostic[diagnostic_count],f'Diagnostic question {diagnostic_count+1} of {len(k.diagnostic)}; establishes initial evidence.', 'diagnostic'
    states={c:mastery(history,c) for c in k.concepts}
    eligible=[c for c,v in k.concepts.items() if all(states[p]['state']=='Mastered' for p in v['prereqs'])]
    last=history[0] if history else None
    streak=0
    if last and last['mode']=='practice':
        for a in history:
            if a['mode']!='practice' or a['concept']!=last['concept']:break
            streak+=1
    rotated=bool(streak>=3 and last['concept'] in eligible and len(eligible)>1)
    pool=[c for c in eligible if not rotated or c!=last['concept']]
    def priority(c):
        s=states[c]
        return (s['state']=='Mastered',0 if last and not last['correct'] and last['concept']==c else 1,s['score'] if s['score'] is not None else -1,c)
    c=min(pool,key=priority);state=states[c]
    target=1 if state['state'] in ('Unassessed','Struggling') else 2 if state['state']=='Developing' else 3
    counts=Counter(a['question'] for a in history)
    recency={a['question']:i for i,a in reversed(list(enumerate(history)))}
    candidates=[q for q,v in k.questions.items() if v['concept']==c]
    if last and len(candidates)>1:candidates=[q for q in candidates if q!=last['question']]
    # Avoid repeating a seen item when an unseen item within one level is available.
    # Never push a struggling learner straight from beginner to advanced merely for novelty.
    close=[q for q in candidates if abs(k.questions[q]['difficulty']-target)<=1]
    if close:candidates=close
    q=min(candidates,key=lambda q:(counts[q],abs(k.questions[q]['difficulty']-target),-recency.get(q,len(history)+1),q))
    score='no answers yet' if state['score'] is None else f"{state['score']:.0f}% across {state['attempts']} recent attempt(s)"
    reason=f"{k.concepts[c]['name']}: {state['state']} ({score}). All direct prerequisites are mastered or none are defined. Target difficulty {target}; available question difficulty {k.questions[q]['difficulty']}."
    if rotated:reason+=f" Switching from {k.concepts[last['concept']]['name']} after {streak} consecutive practice questions; this topic remains available for later review."
    elif last and last['concept']==c and not last['correct']:reason+=' Revisiting the most recent incorrect concept.'
    if counts[q]==0:reason+=' Selecting an unseen question within the available difficulty range.'
    return q,reason,'practice'

def needs_review(history):
    """Two most recent attempts on the last concept were both incorrect."""
    if not history or history[0]['correct']:return False
    recent=[a for a in history if a['concept']==history[0]['concept']][:2]
    return len(recent)==2 and all(not a['correct'] for a in recent)

class Store:
    def __init__(self,path):
        self.path=path
        with self.connect() as db: db.executescript('''CREATE TABLE IF NOT EXISTS profiles(id TEXT PRIMARY KEY, csrf TEXT NOT NULL); CREATE TABLE IF NOT EXISTS attempts(id INTEGER PRIMARY KEY, profile TEXT NOT NULL REFERENCES profiles(id), question TEXT NOT NULL, concept TEXT NOT NULL, option TEXT NOT NULL, correct INTEGER NOT NULL, mode TEXT NOT NULL, reason TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS pending(profile TEXT PRIMARY KEY REFERENCES profiles(id), question TEXT NOT NULL, reason TEXT NOT NULL, mode TEXT NOT NULL, token TEXT NOT NULL);''')
    def connect(self):
        db=sqlite3.connect(self.path, timeout=5);db.row_factory=sqlite3.Row;db.execute('PRAGMA foreign_keys=ON');return db
    def profile(self,pid):
        with self.connect() as db:
            row=db.execute('SELECT * FROM profiles WHERE id=?',(pid,)).fetchone() if pid else None
            if row: return dict(row),False
            p=dict(id=secrets.token_urlsafe(32),csrf=secrets.token_urlsafe(32)); db.execute('INSERT INTO profiles VALUES (?,?)',(p['id'],p['csrf']));return p,True
    def history(self,pid):
        with self.connect() as db:return [dict(r) for r in db.execute('SELECT * FROM attempts WHERE profile=? ORDER BY id DESC',(pid,))]
    def issue(self,pid,k):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE'); row=db.execute('SELECT * FROM pending WHERE profile=?',(pid,)).fetchone()
            if row:return dict(row)
            history=[dict(r) for r in db.execute('SELECT * FROM attempts WHERE profile=? ORDER BY id DESC',(pid,))]
            q,reason,mode=recommend(k,history);token=secrets.token_urlsafe(24)
            db.execute('INSERT INTO pending VALUES (?,?,?,?,?)',(pid,q,reason,mode,token));return dict(profile=pid,question=q,reason=reason,mode=mode,token=token)
    def submit(self,pid,k,token,option):
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE'); row=db.execute('SELECT * FROM pending WHERE profile=?',(pid,)).fetchone()
            if not row or not secrets.compare_digest(row['token'],token): raise ValueError('Question expired or already answered. Return to practice.')
            qid=row['question']; result=k.evaluate(qid,option)
            db.execute('INSERT INTO attempts(profile,question,concept,option,correct,mode,reason) VALUES (?,?,?,?,?,?,?)',(pid,qid,k.questions[qid]['concept'],option,int(result['correct']),row['mode'],row['reason']))
            db.execute('DELETE FROM pending WHERE profile=?',(pid,));return result
