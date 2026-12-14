"""Local-only FastAPI interface. No learner code execution or external API calls."""
from pathlib import Path
import os, secrets, random
from fastapi import FastAPI, Request, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from engine import Knowledge, Store, mastery, recommend, needs_review
BASE=Path(__file__).resolve().parent

def create_app(db_path=None):
    app=FastAPI(title='PyMentor AI',docs_url=None,redoc_url=None,openapi_url=None)
    k=Knowledge(); store=Store(db_path or os.environ.get('PYMENTOR_DB',str(BASE/'learner.db')))
    app.mount('/static',StaticFiles(directory=BASE/'static'),name='static')
    templates=Jinja2Templates(directory=BASE/'templates')
    def context(request):
        p,new=store.profile(request.cookies.get('pymentor_profile'));return p,new,store.history(p['id'])
    def finish(response,p,new):
        if new: response.set_cookie('pymentor_profile',p['id'],httponly=True,samesite='strict',max_age=60*60*24*365)
        response.headers['Cache-Control']='no-store';response.headers['X-Content-Type-Options']='nosniff';response.headers['X-Frame-Options']='DENY';return response
    def render(request,page,p,new,**data):
        return finish(templates.TemplateResponse(request=request,name='index.html',context=dict(page=page,k=k,profile=p,**data)),p,new)
    @app.get('/',response_class=HTMLResponse)
    def home(request:Request):
        p,new,h=context(request); states={c:mastery(h,c) for c in k.concepts}; q,reason,mode=recommend(k,h)
        return render(request,'home',p,new,history=h,states=states,reason=reason,mode=mode,mastered=sum(s['state']=='Mastered' for s in states.values()),correct=sum(a['correct'] for a in h),diagnostic=sum(a['mode']=='diagnostic' for a in h))
    @app.get('/learn',response_class=HTMLResponse)
    def learn(request:Request):
        p,new,h=context(request);return render(request,'learn',p,new,states={c:mastery(h,c) for c in k.concepts})
    @app.get('/practice',response_class=HTMLResponse)
    def practice(request:Request):
        p,new,h=context(request);pending=store.issue(p['id'],k);q=k.questions[pending['question']];opts=list(q['options'].items());random.Random(pending['token']).shuffle(opts)
        return render(request,'practice',p,new,pending=pending,q=q,opts=opts)
    @app.post('/answer')
    def answer(request:Request,token:str=Form(...),option:str=Form(...),csrf:str=Form(...)):
        p,new,h=context(request)
        if new or not secrets.compare_digest(p['csrf'],csrf):raise HTTPException(403,'Invalid session')
        try: store.submit(p['id'],k,token,option)
        except (ValueError,KeyError) as e: raise HTTPException(400,str(e))
        return finish(RedirectResponse('/feedback',status_code=303),p,new)
    @app.get('/feedback',response_class=HTMLResponse)
    def feedback(request:Request):
        p,new,h=context(request)
        if not h:return finish(RedirectResponse('/practice',status_code=303),p,new)
        a=h[0]; result=k.evaluate(a['question'],a['option']);_,reason,mode=recommend(k,h)
        return render(request,'feedback',p,new,a=a,result=result,reason=reason,q=k.questions[a['question']],review_lessons=k.concepts[a['concept']]['lessons'] if needs_review(h) else [])
    @app.get('/progress',response_class=HTMLResponse)
    def progress(request:Request):
        p,new,h=context(request);return render(request,'progress',p,new,history=h,states={c:mastery(h,c) for c in k.concepts})
    @app.get('/knowledge',response_class=HTMLResponse)
    def knowledge(request:Request):
        p,new,h=context(request);return render(request,'knowledge',p,new)
    return app

app=create_app()
