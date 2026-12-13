import os, secrets, hmac, json
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from dotenv import load_dotenv
from typing import Literal
import jwt
from passlib.hash import bcrypt
from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import create_engine, String, Integer, Numeric, Text, DateTime, ForeignKey, select, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session
from mcp.server.fastmcp import FastMCP

load_dotenv(Path(__file__).resolve().parent.parent / '.env.local', override=False)

DATABASE_URL = os.getenv('DATABASE_URL', 'sqlite:///./spendflow.db').replace('postgresql://', 'postgresql+psycopg://', 1)
SECRET = os.getenv('SECRET_KEY', 'local-development-only-change-me')
MCP_KEY = os.getenv('MCP_API_KEY', '')
BASE_URL = (os.getenv('PUBLIC_URL') or os.getenv('RENDER_EXTERNAL_URL') or ('https://' + os.environ['VERCEL_URL'] if os.getenv('VERCEL_URL') else 'http://localhost:8000')).rstrip('/')
engine = create_engine(DATABASE_URL, connect_args={'check_same_thread': False} if DATABASE_URL.startswith('sqlite') else {}, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
class Base(DeclarativeBase): pass
class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
class Budget(Base):
    __tablename__ = 'budgets'
    id: Mapped[int] = mapped_column(primary_key=True)
    department: Mapped[str] = mapped_column(String(100), unique=True)
    allocated: Mapped[Decimal] = mapped_column(Numeric(16,2))
class Purchase(Base):
    __tablename__ = 'purchases'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    department: Mapped[str] = mapped_column(String(100))
    vendor: Mapped[str] = mapped_column(String(200))
    requester: Mapped[str] = mapped_column(String(120))
    justification: Mapped[str] = mapped_column(Text)
    priority: Mapped[str] = mapped_column(String(10), default='medium')
    required_date: Mapped[str] = mapped_column(String(10), default='')
    items_json: Mapped[str] = mapped_column(Text)
    total: Mapped[Decimal] = mapped_column(Numeric(16,2))
    status: Mapped[str] = mapped_column(String(20), default='draft')
    source: Mapped[str] = mapped_column(String(20), default='manual')
    rejection_reason: Mapped[str] = mapped_column(Text, default='')
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
class Audit(Base):
    __tablename__ = 'audit'
    id: Mapped[int] = mapped_column(primary_key=True)
    purchase_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    actor: Mapped[str] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
class Item(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    quantity: Decimal = Field(gt=0, le=1000000, decimal_places=2)
    unit_price: Decimal = Field(ge=0, le=100000000, decimal_places=2)
class PurchaseIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    department: str = Field(min_length=1, max_length=100)
    vendor: str = Field(min_length=1, max_length=200)
    requester: str = Field(default='Demo Manager', min_length=1, max_length=120)
    justification: str = Field(min_length=1, max_length=5000)
    priority: Literal['low','medium','high'] = 'medium'
    required_date: str = ''
    items: list[Item] = Field(min_length=1, max_length=50)
class Login(BaseModel):
    email: str
    password: str
class Decision(BaseModel):
    action: Literal['submit','approve','reject','cancel']
    reason: str = ''
class BudgetIn(BaseModel):
    allocated: Decimal = Field(ge=0, le=1000000000, decimal_places=2)
def db():
    with SessionLocal() as s: yield s
def auth(request: Request):
    token = request.headers.get('Authorization', '').removeprefix('Bearer ')
    try:
        payload = jwt.decode(token, SECRET, algorithms=['HS256'])
        if payload.get('sub') != 'demo@spendflow.app': raise ValueError()
    except Exception: raise HTTPException(401, 'Sign in required')
    return payload['sub']
def totals(s, department):
    b = s.scalar(select(Budget).where(Budget.department == department))
    approved = s.scalar(select(func.coalesce(func.sum(Purchase.total),0)).where(Purchase.department == department, Purchase.status == 'approved'))
    pending = s.scalar(select(func.coalesce(func.sum(Purchase.total),0)).where(Purchase.department == department, Purchase.status == 'submitted'))
    allocated = b.allocated if b else Decimal('0')
    return {'department': department, 'allocated': float(allocated), 'approved': float(approved), 'pending': float(pending), 'remaining': float(allocated-approved)}
def serialize(p, s):
    return {'id':p.id, 'reference':f'SF-{p.id:05}', 'title':p.title, 'department':p.department, 'vendor':p.vendor, 'requester':p.requester, 'justification':p.justification, 'priority':p.priority, 'required_date':p.required_date, 'items':json.loads(p.items_json), 'total':float(p.total), 'currency':'INR', 'status':p.status, 'source':p.source, 'rejection_reason':p.rejection_reason, 'created_at':p.created_at.isoformat(), 'budget':totals(s,p.department)}
def create_purchase(data, source, actor):
    with SessionLocal.begin() as s:
        if not s.scalar(select(Budget).where(Budget.department==data.department)): raise ValueError('Unknown department')
        total = sum((i.quantity * i.unit_price for i in data.items), Decimal('0')).quantize(Decimal('.01'))
        p = Purchase(**data.model_dump(exclude={'items'}), items_json=json.dumps([i.model_dump(mode='json') for i in data.items]), total=total, source=source)
        s.add(p); s.flush(); s.add(Audit(purchase_id=p.id, action='created via '+source, actor=actor)); result=serialize(p,s)
        result['url'] = f'{BASE_URL}/requests/{p.id}'
        return result
mcp = FastMCP('SpendFlow', stateless_http=True, json_response=True, streamable_http_path='/', host='0.0.0.0')
@mcp.tool()
def create_purchase_request(title: str, department: str, vendor: str, justification: str, items: list[Item], requester: str='Demo Manager', priority: Literal['low','medium','high']='medium', required_date: str='') -> dict:
    """Create and save a draft purchase request. Never approves a purchase."""
    try: return create_purchase(PurchaseIn(title=title,department=department,vendor=vendor,justification=justification,items=items,requester=requester,priority=priority,required_date=required_date),'claude','Claude connector')
    except ValueError as e: return {'error':str(e)}
@mcp.tool()
def list_purchase_requests() -> list[dict]:
    """List recent purchase requests in the demo workspace."""
    with SessionLocal() as s: return [serialize(p,s) for p in s.scalars(select(Purchase).order_by(Purchase.id.desc()).limit(100))]
mcp_app = mcp.streamable_http_app()
@asynccontextmanager
async def lifespan(app):
    if DATABASE_URL.startswith('sqlite') or os.getenv('ALLOW_CREATE_TABLES') == '1': Base.metadata.create_all(engine)
    with SessionLocal.begin() as s:
        if not s.scalar(select(User).where(User.email=='demo@spendflow.app')): s.add(User(email='demo@spendflow.app', password_hash=bcrypt.hash('SpendFlowDemo2026!')))
        for name in ['Engineering','Marketing','Operations','Human Resources','Finance']:
            if not s.scalar(select(Budget).where(Budget.department==name)): s.add(Budget(department=name,allocated=Decimal('1000000')))
    async with mcp.session_manager.run(): yield
app = FastAPI(title='SpendFlow', lifespan=lifespan)
@app.middleware('http')
async def protect_mcp(request, call_next):
    if request.scope['path'] == '/mcp':
        request.scope['path'] = '/mcp/'
        request.scope['raw_path'] = b'/mcp/'
    if request.url.path.rstrip('/') == '/mcp':
        supplied = request.headers.get('authorization','').removeprefix('Bearer ')
        if not MCP_KEY or not hmac.compare_digest(supplied,MCP_KEY): return JSONResponse({'detail':'Unauthorized'}, status_code=401)
    return await call_next(request)
@app.get('/health')
def health(): return {'status':'ok'}
@app.post('/api/login')
def login(body: Login, s: Session=Depends(db)):
    user=s.scalar(select(User).where(User.email==body.email))
    if not user or not bcrypt.verify(body.password,user.password_hash): raise HTTPException(401,'Invalid email or password')
    return {'token':jwt.encode({'sub':user.email,'exp':datetime.now(timezone.utc)+timedelta(hours=8)},SECRET,algorithm='HS256')}
@app.get('/api/requests')
def requests_list(s: Session=Depends(db), user=Depends(auth)):
    return [serialize(p,s) for p in s.scalars(select(Purchase).order_by(Purchase.id.desc()).limit(500))]
@app.post('/api/requests')
def request_create(data: PurchaseIn, user=Depends(auth)):
    try: return create_purchase(data,'manual',user)
    except ValueError as e: raise HTTPException(400,str(e))
@app.get('/api/requests/{id}')
def request_get(id:int,s: Session=Depends(db),user=Depends(auth)):
    p=s.get(Purchase,id)
    if not p: raise HTTPException(404,'Request not found')
    return serialize(p,s)
@app.put('/api/requests/{id}')
def request_edit(id:int,data:PurchaseIn,s:Session=Depends(db),user=Depends(auth)):
    p=s.get(Purchase,id)
    if not p: raise HTTPException(404,'Request not found')
    if p.status != 'draft': raise HTTPException(409,'Only drafts can be edited')
    if not s.scalar(select(Budget).where(Budget.department==data.department)): raise HTTPException(400,'Unknown department')
    for k,v in data.model_dump(exclude={'items'}).items(): setattr(p,k,v)
    p.items_json=json.dumps([i.model_dump(mode='json') for i in data.items]); p.total=sum((i.quantity*i.unit_price for i in data.items),Decimal('0')).quantize(Decimal('.01'))
    s.add(Audit(purchase_id=id,action='edited',actor=user)); s.commit(); return serialize(p,s)
@app.post('/api/requests/{id}/transition')
def change_status(id:int, body:Decision,s:Session=Depends(db),user=Depends(auth)):
    p=s.scalar(select(Purchase).where(Purchase.id==id).with_for_update())
    if not p: raise HTTPException(404,'Request not found')
    target={'submit':'submitted','approve':'approved','reject':'rejected','cancel':'cancelled'}[body.action]
    if target not in ({'draft':{'submitted','cancelled'},'submitted':{'approved','rejected','cancelled'}}.get(p.status,set())): raise HTTPException(409,'Invalid status transition')
    if target=='rejected' and not body.reason.strip(): raise HTTPException(400,'Rejection reason required')
    if target=='approved':
        b=s.scalar(select(Budget).where(Budget.department==p.department).with_for_update())
        approved = s.scalar(select(func.coalesce(func.sum(Purchase.total), 0)).where(Purchase.department == p.department, Purchase.status == 'approved'))
        if not b or b.allocated - approved < p.total: raise HTTPException(409,'Insufficient budget')
    p.status=target; p.rejection_reason=body.reason if target=='rejected' else ''; s.add(Audit(purchase_id=id,action=target,actor=user)); s.commit(); return serialize(p,s)
@app.get('/api/budgets')
def budgets(s:Session=Depends(db),user=Depends(auth)): return [totals(s,b.department) for b in s.scalars(select(Budget).order_by(Budget.department))]
@app.put('/api/budgets/{department}')
def budget_update(department:str,body:BudgetIn,s:Session=Depends(db),user=Depends(auth)):
    b=s.scalar(select(Budget).where(Budget.department==department).with_for_update())
    if not b: raise HTTPException(404,'Department not found')
    if body.allocated < s.scalar(select(func.coalesce(func.sum(Purchase.total), 0)).where(Purchase.department == department, Purchase.status == 'approved')): raise HTTPException(409,'Allocation cannot be less than approved spending')
    b.allocated=body.allocated; s.add(Audit(action='budget updated: '+department,actor=user)); s.commit(); return totals(s,department)
@app.get('/api/activity')
def activity(s:Session=Depends(db),user=Depends(auth)):
    return [{'id':a.id,'purchase_id':a.purchase_id,'action':a.action,'actor':a.actor,'created_at':a.created_at.isoformat()} for a in s.scalars(select(Audit).order_by(Audit.id.desc()).limit(200))]
frontend = Path(__file__).resolve().parent.parent / 'frontend' / 'dist'
if frontend.exists():
    app.mount('/assets', StaticFiles(directory=frontend / 'assets'), name='assets')
app.mount('/mcp', mcp_app)
@app.get('/{path:path}')
def spa(path: str):
    if path.startswith(('api/', 'mcp', 'health', 'ready')): raise HTTPException(404, 'Not found')
    if frontend.exists(): return FileResponse(frontend / 'index.html')
    raise HTTPException(404, 'Frontend not built')

