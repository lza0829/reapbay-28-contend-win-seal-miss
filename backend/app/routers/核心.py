import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 双亲争收, 等待半截收割, 僵尸挂账, 胜出收号封印
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


def _封印拒(e: Exception) -> HTTPException:
    """封印闸/争收失败闭统一映射 409，错码字段分家（题28 带 28 前缀）。

    detail 用 dict，响应体为 {"detail": {"错码": ..., "文": ...}}，
    前端与测试统一从 detail.错码 取，普通争收落败仍是纯文本 detail。
    """
    错码 = getattr(e, "错码", None)
    if 错码:
        return HTTPException(409, {"错码": 错码, "文": str(e)})
    return HTTPException(409, str(e))


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "收尸湾"}


@api.get("/总览")
def 总览():
    c = 连接()
    try:
        return 进程信号收尸.总览(c)
    finally:
        c.close()


@api.get("/空桩")
def 空桩列表():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 空桩 ORDER BY 名").fetchall()]
    c.close()
    return rows


@api.get("/进程树")
def 列进程():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 进程树 ORDER BY 入树时, 进程号").fetchall()]
    c.close()
    return rows


class 进程入(BaseModel):
    进程号: str
    名: str
    父进程号: str = "1"


@api.post("/进程树")
def 写进程(body: 进程入):
    c = 连接()
    try:
        return 进程信号收尸.登记进程(c, body.进程号, body.名, body.父进程号)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/信号廊")
def 列信号():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 信号廊 ORDER BY 投递时 DESC").fetchall()]
    c.close()
    return rows


class 信号入(BaseModel):
    目标进程号: str
    信号名: str = "SIGTERM"


@api.post("/信号廊/投递")
def 投递(body: 信号入):
    c = 连接()
    try:
        return 进程信号收尸.投递信号(c, body.目标进程号, body.信号名)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 掩码入(BaseModel):
    进程号: str
    信号掩码: str = ""


@api.post("/进程树/掩码")
def 设掩码(body: 掩码入):
    c = 连接()
    p = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (body.进程号,)).fetchone()
    if not p:
        c.close()
        raise HTTPException(404, "进程不存在")
    c.execute(
        "UPDATE 进程树 SET 信号掩码=?, 更新时=? WHERE 进程号=?",
        (body.信号掩码, 现在(), body.进程号),
    )
    c.commit()
    c.close()
    return {"ok": True, "进程号": body.进程号, "信号掩码": body.信号掩码}


@api.get("/退出账")
def 列退出():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 退出账 ORDER BY 退出时 DESC").fetchall()]
    c.close()
    return rows


class 退出入(BaseModel):
    进程号: str
    退出码: int = 0


@api.post("/退出账/标记")
def 标记退出(body: 退出入):
    c = 连接()
    try:
        return 进程信号收尸.标记退出(c, body.进程号, body.退出码)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸账")
def 列收尸():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收尸账 ORDER BY 收割时 DESC").fetchall()]
    c.close()
    return rows


@api.get("/收割队列")
def 列队列():
    c = 连接()
    rows = [行(r) for r in c.execute("SELECT * FROM 收割队列 ORDER BY 编号").fetchall()]
    c.close()
    return rows


class 收割入(BaseModel):
    僵尸进程号: str
    收割方: str | None = None


@api.post("/收尸账/收割")
def 收割(body: 收割入):
    c = 连接()
    try:
        return 进程信号收尸.收割僵尸(c, body.僵尸进程号, body.收割方)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.get("/收尸验")
def 收尸验(进程号: str | None = None):
    c = 连接()
    try:
        return 进程信号收尸.校验收尸(c, 进程号)
    finally:
        c.close()




class 备尸入(BaseModel):
    僵尸进程号: str
    名: str = "待收僵尸"


@api.post("/争收/备尸")
def 争收备尸(body: 备尸入):
    c = 连接()
    try:
        return 双亲争收.建僵尸(c, body.僵尸进程号, body.名)
    except 双亲争收.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 对撞入(BaseModel):
    僵尸进程号: str
    等待方甲: str
    等待方乙: str


@api.post("/争收/对撞")
def 争收对撞(body: 对撞入):
    """真双线程对撞：两个等待方各持独立连接，同步屏障后同时争收同一僵尸。

    禁止单线程连调两次冒充争收——这里两个线程各开各的 sqlite 连接，
    在 BEGIN IMMEDIATE 上真实抢锁；败方失败闭，回包文案固定含「争收落败」。
    """
    import threading

    桶: dict[str, dict] = {}
    障 = threading.Barrier(2, timeout=10)

    def _等待方(键: str, 收割方: str) -> None:
        c = 连接()
        try:
            障.wait()
            回包 = 双亲争收.争收(c, body.僵尸进程号, 收割方)
            桶[键] = {"胜出": True, "回包": 回包}
        except Exception as e:  
            桶[键] = {"胜出": False, "错": str(e)}
        finally:
            c.close()

    t1 = threading.Thread(target=_等待方, args=("甲", body.等待方甲), name="等待方甲")
    t2 = threading.Thread(target=_等待方, args=("乙", body.等待方乙), name="等待方乙")
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    c = 连接()
    try:
        核 = 双亲争收.核证(c, body.僵尸进程号)
        账 = c.execute(
            "SELECT 收号,收割方,有效 FROM 收尸账 WHERE 僵尸进程号=? ORDER BY 收割时",
            (body.僵尸进程号,),
        ).fetchall()
    finally:
        c.close()
    胜出方 = next(
        (k for k, v in 桶.items() if v.get("胜出")), None
    )
    return {
        "僵尸进程号": body.僵尸进程号,
        "臂": 双亲争收.取臂(),
        "甲": 桶.get("甲"),
        "乙": 桶.get("乙"),
        "胜出场数": sum(1 for v in 桶.values() if v.get("胜出")),
        "胜出方": 胜出方,
        "胜出进程号": (桶.get(胜出方, {}).get("回包", {}) or {}).get("胜出进程号")
        if 胜出方
        else None,
        
        "败方空手": (
            sum(1 for v in 桶.values() if v.get("胜出")) == 1
            and all(
                双亲争收.争收落败 in v.get("错", "")
                for v in 桶.values()
                if not v.get("胜出")
            )
        ),
        "核证": 核,
        "收尸账行": [dict(r) for r in 账],
    }


class 争收入(BaseModel):
    僵尸进程号: str
    收割方: str
    证据收号: str | None = None
    租约戳: str | None = None


@api.post("/争收")
def 争收一口(body: 争收入):
    """单口争收（正例对照）：一个等待方收一口，有效收号恒一。"""
    c = 连接()
    try:
        return 双亲争收.争收(
            c, body.僵尸进程号, body.收割方, body.证据收号, body.租约戳
        )
    except 双亲争收.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 抹证入(BaseModel):
    僵尸进程号: str


@api.post("/争收/抹证")
def 争收抹证(body: 抹证入):
    c = 连接()
    try:
        r = 双亲争收.抹证(c, body.僵尸进程号)
        r["抹后核证"] = 双亲争收.核证(c, body.僵尸进程号)
        return r
    except 双亲争收.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


class 半截入(BaseModel):
    僵尸进程号: str
    收割方: str


@api.post("/争收/半截")
def 争收半截(body: 半截入):
    """半截收割：故障注入使态清已占、证据未提交时炸，整笔回滚。

    拉起后核证：态仍为僵尸、队列仍待收、有效收号数为 0。
    """
    c = 连接()
    try:
        try:
            等待半截收割.半截争收(c, body.僵尸进程号, body.收割方)
            raise HTTPException(500, "半截收割未按预期失败")
        except 双亲争收.收尸异常 as e:
            错文 = str(e)
        return {
            "半截失败": 错文,
            "拉起后核证": 双亲争收.核证(c, body.僵尸进程号),
            "有效收号数": 僵尸挂账.有效收号数(c, body.僵尸进程号),
        }
    finally:
        c.close()


@api.get("/争收/核证")
def 争收核证(僵尸进程号: str):
    c = 连接()
    try:
        return 双亲争收.核证(c, 僵尸进程号)
    except 双亲争收.收尸异常 as e:
        raise HTTPException(404, str(e)) from e
    finally:
        c.close()


@api.get("/争收/挂账")
def 争收挂账():
    c = 连接()
    try:
        return 僵尸挂账.挂账摘要(c)
    finally:
        c.close()


@api.get("/争收租约")
def 列租约():
    c = 连接()
    rows = [dict(r) for r in c.execute("SELECT * FROM 争收租约 ORDER BY 占用时").fetchall()]
    c.close()
    return rows


class 臂入(BaseModel):
    臂: str


@api.get("/争收/臂")
def 取争收臂():
    return {"臂": 双亲争收.取臂(), "可选": [双亲争收.租约戳臂, 双亲争收.收号行臂]}


@api.post("/争收/臂")
def 设争收臂(body: 臂入):
    try:
        return {"ok": True, "臂": 双亲争收.设臂(body.臂)}
    except 双亲争收.收尸异常 as e:
        raise HTTPException(409, str(e)) from e


@api.post("/演示/复位")
def 演示复位():
    c = 连接()
    try:
        return 进程信号收尸.演示复位(c)
    finally:
        c.close()


@api.post("/演示/父子退出")
def 演示父子():
    c = 连接()
    try:
        进程信号收尸.演示复位(c)
        进程信号收尸.登记进程(c, "100", "父演示", "1")
        进程信号收尸.登记进程(c, "101", "子演示", "100")
        进程信号收尸.投递信号(c, "100", "SIGTERM")
        ex = 进程信号收尸.标记退出(c, "100", 15)
        child = 行(c.execute("SELECT * FROM 进程树 WHERE 进程号='101'").fetchone())
        return {"退出": ex, "子进程": child, "校验": 进程信号收尸.校验收尸(c)}
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()


@api.post("/演示/收割")
def 演示收割():
    c = 连接()
    try:
        z = c.execute("SELECT 进程号 FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号 LIMIT 1").fetchone()
        if not z:
            进程信号收尸.演示复位(c)
            进程信号收尸.登记进程(c, "200", "待收演示", "1")
            进程信号收尸.标记退出(c, "200", 0)
            zpid = "200"
        else:
            zpid = z["进程号"]
        return 进程信号收尸.收割僵尸(c, zpid)
    except 进程信号收尸.收尸异常 as e:
        raise HTTPException(409, str(e)) from e
    finally:
        c.close()

from app.modules import 胜出收号封印 as _封印模块


@api.get("/核证/胜出封印")
def 取核证_28(键: str | None = None):
    """封印落表现场：在封行、争收集合钉一核口、错码分家清单。"""
    conn = 连接()
    try:
        return _封印模块.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/胜出封印/巡检")
def 巡检核证_28(payload: dict | None = None):
    return _封印模块.巡检包(payload or {})


class 再投入(BaseModel):
    僵尸进程号: str
    再投方: str
    封印号: str | None = None


@api.post("/争收/再投")
def 争收再投(body: 再投入):
    """败方再投入口（与改胜出入口拆开跑）。

    卡口专盯胜出落成后的败方再投：同票整拒双胜；无封印错码
    「28-胜出收号封印空」，邻子封印错码「28-邻子封印拒」。
    不与管关闭世代题共用错码或夹具后缀。
    """
    c = 连接()
    try:
        _封印模块.再投闸(c, body.僵尸进程号, body.再投方, body.封印号)
    except _封印模块.收尸异常 as e:
        # 再投闸失败闭已 ROLLBACK，不写任何账，胜出绿维持；前端核证格同屏展示
        raise _封印拒(e) from e
    finally:
        c.close()


class 改胜出入(BaseModel):
    僵尸进程号: str
    手改胜出父号: str


@api.post("/争收/改胜出")
def 争收改胜出(body: 改胜出入):
    """改胜出入口（与败方再投入口拆开跑）：胜出父号只读，手改提交整拒。

    无封印 →「28-胜出收号封印空」；封印在位 →「28-胜出宣称冻结」。
    """
    c = 连接()
    try:
        _封印模块.改胜出闸(c, body.僵尸进程号, body.手改胜出父号)
    except _封印模块.收尸异常 as e:
        raise _封印拒(e) from e
    finally:
        c.close()


class 揭封入(BaseModel):
    僵尸进程号: str


@api.post("/争收/揭封印")
def 争收揭封印(body: 揭封入):
    """揭封印（双胜例路径）：在封行置「已揭」留痕；其后再投按拍中臂收口。"""
    c = 连接()
    try:
        r = _封印模块.揭封印(c, body.僵尸进程号)
        r["揭后核证"] = 双亲争收.核证(c, body.僵尸进程号)
        return r
    except _封印模块.收尸异常 as e:
        raise _封印拒(e) from e
    finally:
        c.close()


@api.get("/争收/争收集合")
def 争收集合口(僵尸进程号: str):
    """争收集合接口（语义名钉死「争收集合」）：与页角同源同数，基数恒 ≤1。"""
    c = 连接()
    try:
        if not c.execute(
            "SELECT 1 FROM 进程树 WHERE 进程号=?", (僵尸进程号,)
        ).fetchone():
            raise HTTPException(404, f"进程 {僵尸进程号} 不在树")
        集合 = _封印模块.争收集合(c, 僵尸进程号)
        return {
            "僵尸进程号": 僵尸进程号,
            "争收集合": 集合,
            "争收集合基数": len(集合),
            "胜出集合钉一": len(集合) <= 1,
        }
    finally:
        c.close()

