import time
import uuid
from typing import Optional
from fastapi import FastAPI,Request,HTTPException,Path,Query,Depends,status
from fastapi.responses import JSONResponse
from pydantic import BaseModel,Field
fake_db: dict[str,dict] = {}
def success(data=None,message: str = "ok"):
    return {"code":0,"message":message,"data":data}
class TodoCreate(BaseModel):
    title: str = Field(...,min_length=1,max_length=50,description="任务标题")
    done: bool = Field(False,description="是否完成")
    priority: int = Field(1,ge=1,le=3,description="优先级1-3")
class TodoUpdate(BaseModel):
    title: Optional[str] = Field(None,min_length=1,max_length=50)
    done: Optional[bool] = None
    priority: Optional[int] = Field(None,ge=1,le=3)
app = FastAPI(
    title="待办事项API",
    description="入门级FastAPI实战:参数校验/pydantic/依赖注入/中间件/统一响应",
    version="1.0.0",
)
@app.middleware("http")
async def add_process_time(request: Request,call_next):
    request_id = uuid.uuid4().hex[:8]
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    cost = (time.perf_counter() - start)*1000
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = f"{cost:.2f}ms"
    return response
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request,exc: HTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"code":exc.status_code,"message":exc.detail,"data":None},
    )
@app.exception_handler(Exception)
async def all_exception_handler(request: Request,exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code":500,"message":"服务器内部错误","data":None},
    )
def get_todo_or_404(todo_id: str = Path(...,description="任务ID")) -> dict:
    todo = fake_db.get(todo_id)
    if not todo:
        raise HTTPException(status_code=404,detail=f"任务{todo_id}不存在")
    return todo
def pagination(page: int = Query(1,ge=1,description="页码,从1开始"),size: int = Query(10,ge=1,le=100,description="每页条数,最大100")) -> dict:
    return {"page":page,"size":size}
@app.get("/",summary="服务健康检查")
async def root():
    return success({"service":"特办事项API","docs":"/docs","count":len(fake_db)})
@app.post("/todos",status_code=status.HTTP_201_CREATED,summary="新建任务")
async def create_todo(payload: TodoCreate):
    todo_id = uuid.uuid4().hex[:8]
    todo = {"id":todo_id,**payload.model_dump()}
    fake_db[todo_id] = todo
    return success(todo,"创建成功")
@app.get("/todos",summary="任务分表(分页+筛选)")
async def list_todos(
    done: Optional[bool] = Query(None,description="按完成状态筛选"),
    keyword: Optional[str] = Query(None,description="标题关键词"),
    pager: dict = Depends(pagination),
    
):
    items = list(fake_db.values())
    if done is not None:
        items = [i for i in items if i ["done"] == done]
    if keyword:
        items = [i for i in items if keyword in i["title"]]
    items.sort(key=lambda i: i["priority"])
    total = len(items)
    start = (pager["page"] - 1) * pager["size"]
    paged = items[start:start + pager["size"]]
    return success({
        "items":paged,
        "total":total,
        "page":pager["page"],
        "size":pager["size"],
        "pages":(total + pager["size"] - 1) // pager["size"],

    })
@app.get("/todos/{todo_id}",summary="查询单个任务")
async def update_todo(todo_id: str,payload: TodoCreate):
    if todo_id not in fake_db:
        raise HTTPException(status_code=404,detail=f"任务{todo_id}不存在")
    fake_db[todo_id] = {"id":todo_id,**payload.moodel.dump()}
    return success(fake_db[todo_id],"更新成功")
@app.patch("/todos/{todo_id}",summary="部分更新任务")
async def  patch_todo(todo: dict = Depends(get_todo_or_404),payload: TodoCreate = None):
    for key,value in payload.model_dump(exclude_unset=True).items():
        todo[key] = value
    return success(todo,"修改成功")
@app.delete("/todos/{todo_id}",status_code=status.HTTP_204_NO_CONTENT,summary="删除任务")
async def delete_todo(todo: dict = Depends(get_todo_or_404)):
    fake_db.pop(todo["id"],None)
    return None

