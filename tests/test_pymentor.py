import re
import pytest
from fastapi.testclient import TestClient
from engine import Knowledge, Store, mastery, recommend
from app import create_app

@pytest.fixture(scope='module')
def k(): return Knowledge()

def attempt(c,correct,q='test',mode='practice'): return dict(concept=c,correct=correct,question=q,mode=mode)

def test_ontology(k):
    assert len(k.questions)==102 and len(k.concepts)==17 and len(k.graph)==3618

@pytest.mark.parametrize('answers,expected',[([], 'Unassessed'),([1], 'Unassessed'),([1,1], 'Unassessed'),([0,0,0],'Struggling'),([1,0,0],'Struggling'),([1,1,0],'Developing'),([1,1,1],'Mastered'),([1,1,1,0],'Proficient'),([1,1,0,0,0],'Developing'),([1,1,1,1,0],'Proficient'),([1,1,1,1,1,0],'Mastered')])
def test_mastery(answers,expected): assert mastery([attempt('a',v) for v in answers],'a')['state']==expected

def test_mastery_ignores_other_concepts(): assert mastery([attempt('a',1),attempt('b',0),attempt('a',1),attempt('a',1)],'a')['state']=='Mastered'

@pytest.mark.parametrize('index',range(4))
def test_diagnostic(k,index):
    h=[attempt(k.questions[q]['concept'],1,q,'diagnostic') for q in k.diagnostic[:index]]
    assert recommend(k,h)[0]==k.diagnostic[index]

def diagnostic(k):return [attempt(k.questions[q]['concept'],1,q,'diagnostic') for q in k.diagnostic[::-1]]

def test_adaptive_eligible(k):
    h=diagnostic(k);q,reason,mode=recommend(k,h);assert mode=='practice'; assert all(mastery(h,p)['state']=='Mastered' for p in k.concepts[k.questions[q]['concept']]['prereqs'])

def test_remediation(k):
    q=next(q for q,v in k.questions.items() if v['concept']=='ForLoopConcept');h=[attempt('ForLoopConcept',0,q)]+diagnostic(k);n,reason,_=recommend(k,h);assert k.questions[n]['concept']=='ForLoopConcept' and n!=q and 'Revisiting' in reason

def test_prerequisite_blocks(k):
    q=next(q for q,v in k.questions.items() if v['concept']=='NestedLoopConcept');h=[attempt('NestedLoopConcept',0,q)]+diagnostic(k);n,_,_=recommend(k,h);assert k.questions[n]['concept']!='NestedLoopConcept'

def test_mastered_unlocks(k):
    h=diagnostic(k)+[attempt(c,1) for c in ['IfConcept','ForLoopConcept'] for _ in range(5)]
    q,_,_=recommend(k,h);assert k.questions[q]['concept'] not in ('IfConcept','ForLoopConcept')

def test_correct_options(k):
    for q,v in k.questions.items(): assert k.evaluate(q,v['correct'])['correct']

def test_wrong_options(k):
    for q,v in k.questions.items():
        for o in v['options']:
            if o!=v['correct']:assert not k.evaluate(q,o)['correct']

def test_mapped_feedback(k):
    q=next(q for q,v in k.questions.items() if v['concept']=='RangeConcept');o=next(o for o in k.questions[q]['options'] if o.endswith('_misconception'));r=k.evaluate(q,o);assert r['misconception_id']=='RangeStartsAtOne' and r['lesson'] and r['feedback']

def test_unknown_option(k):
    with pytest.raises(ValueError): k.evaluate(next(iter(k.questions)),'bad')

def test_unmapped_feedback(k):
    q=next(iter(k.questions));o=next(o for o in k.questions[q]['options'] if o.endswith('_other'));assert k.evaluate(q,o)['misconception'] is None

def test_store(k,tmp_path):
    s=Store(tmp_path/'x.db');p,_=s.profile(None);pending=s.issue(p['id'],k);assert s.issue(p['id'],k)==pending
    s.submit(p['id'],k,pending['token'],k.questions[pending['question']]['correct']); assert len(s.history(p['id']))==1
    with pytest.raises(ValueError):s.submit(p['id'],k,pending['token'],k.questions[pending['question']]['correct'])
    assert len(Store(tmp_path/'x.db').history(p['id']))==1

def test_profile_isolation(k,tmp_path):
    s=Store(tmp_path/'x.db');p,_=s.profile(None);p2,_=s.profile(None);a=s.issue(p['id'],k);s.submit(p['id'],k,a['token'],k.questions[a['question']]['correct']);assert s.history(p2['id'])==[]

@pytest.fixture
def client(tmp_path): return TestClient(create_app(tmp_path/'web.db'))

@pytest.mark.parametrize('path',['/','/learn','/practice','/progress','/knowledge','/static/style.css'])
def test_pages(client,path): assert client.get(path).status_code==200

def get_form(client):
    r=client.get('/practice'); return {name:re.search('name="'+name+'" value="([^"]+)"',r.text).group(1) for name in ['token','csrf','option']}

def test_submit(client):
    f=get_form(client);r=client.post('/answer',data=f);assert r.status_code==200 and 'Answer feedback' in r.text;assert 'Recent activity' in client.get('/progress').text

def test_duplicate(client):
    f=get_form(client);assert client.post('/answer',data=f).status_code==200;assert client.post('/answer',data=f).status_code==400

def test_csrf(client):
    f=get_form(client);f['csrf']='invalid';assert client.post('/answer',data=f).status_code==403

def test_invalid_option(client):
    f=get_form(client);f['option']='invalid';assert client.post('/answer',data=f).status_code==400

def test_sql_injection(client):
    f=get_form(client);f['option']="'; DROP TABLE attempts; --";assert client.post('/answer',data=f).status_code==400;assert client.get('/progress').status_code==200

def test_diagnostic_to_practice(client):
    for _ in range(4):assert client.post('/answer',data=get_form(client)).status_code==200
    assert 'Practice arena' in client.get('/practice').text and 'Continue adaptive practice' in client.get('/').text

def test_feedback_before_answer(client): assert client.get('/feedback').url.path=='/practice'


def test_all_concepts_have_all_difficulties(k):
    for c in k.concepts:assert {v['difficulty'] for v in k.questions.values() if v['concept']==c}=={1,2,3}

def test_rotation_after_three(k):
    qs=[q for q,v in k.questions.items() if v['concept']=='ForLoopConcept']
    h=[attempt('ForLoopConcept',0,q) for q in qs[:3]]+diagnostic(k)
    q,reason,_=recommend(k,h)
    assert k.questions[q]['concept']!='ForLoopConcept' and 'Switching' in reason
    assert all(mastery(h,p)['state']=='Mastered' for p in k.concepts[k.questions[q]['concept']]['prereqs'])

def test_two_errors_trigger_review(k):
    from engine import needs_review
    assert needs_review([attempt('ForLoopConcept',0),attempt('IfConcept',1),attempt('ForLoopConcept',0)])
    assert not needs_review([attempt('ForLoopConcept',0),attempt('ForLoopConcept',1)])
    assert not needs_review([attempt('ForLoopConcept',1),attempt('ForLoopConcept',0)])

def test_persistent_errors_do_not_block_independent_path(k):
    h=diagnostic(k);seen=set();streak=0;last=None
    for _ in range(40):
        q,reason,mode=recommend(k,h);c=k.questions[q]['concept'];seen.add(c)
        streak=streak+1 if c==last else 1;last=c
        assert streak<=3
        assert all(mastery(h,p)['state']=='Mastered' for p in k.concepts[c]['prereqs'])
        h.insert(0,attempt(c,c!='ForLoopConcept',q,mode))
    assert len(seen)>1 and mastery(h,'ForLoopConcept')['state']!='Mastered'

def test_avoid_seen_question_when_unseen_close_exists(k):
    q=next(q for q,v in k.questions.items() if v['concept']=='ForLoopConcept')
    h=[attempt('ForLoopConcept',0,q)]+diagnostic(k)
    nxt,_,_=recommend(k,h)
    assert nxt not in {a['question'] for a in h}
    assert k.questions[nxt]['difficulty']<=2

def test_original_questions_remain(k):
    assert sum('_V2_' not in q for q in k.questions)==68

def test_review_is_shown_in_feedback_page(tmp_path,k):
    path=tmp_path/'review.db';client=TestClient(create_app(path));client.get('/')
    pid=client.cookies.get('pymentor_profile');s=Store(path)
    # Fill the four diagnostics, then give two wrong practice answers on for loops.
    for _ in range(4):
        row=s.issue(pid,k);q=k.questions[row['question']]
        choice=q['correct'] if q['concept']!='ForLoopConcept' else next(o for o in q['options'] if o!=q['correct'])
        s.submit(pid,k,row['token'],choice)
    row=s.issue(pid,k);q=k.questions[row['question']];assert q['concept']=='ForLoopConcept'
    s.submit(pid,k,row['token'],next(o for o in q['options'] if o!=q['correct']))
    r=client.get('/feedback');assert r.status_code==200 and 'Review before continuing' in r.text
