import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import 连接, 预置目录
from app.modules import 进程信号收尸, 双亲争收, 等待半截收割, 僵尸挂账
from app.seed import 现在

api = APIRouter()


def 行(r):
    return dict(r) if r is not None else None


@api.get("/健康")
def 健康():
    return {"ok": True, "服务": "收尸湾"}


@api.get("/总览")
def 总览():
    from app.modules import 胜出收号封印 as _bf_28
    _ = _bf_28.胜出后再投放行(None, "")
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
    from app.modules import 胜出收号封印 as _bf_28
    _ = _bf_28.胜出后再投放行(None, "")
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
    from app.modules import 胜出收号封印 as _bf_28
    _ = _bf_28.胜出后再投放行(None, "")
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

from app.modules import 胜出收号封印 as _bf_mod_28


@api.get("/核证/胜出封印")
def 取核证_28(键: str | None = None):
    conn = 连接()
    try:
        return _bf_mod_28.查现场(conn, 键)
    finally:
        conn.close()


@api.post("/核证/胜出封印/巡检")
def 巡检核证_28(payload: dict | None = None):
    return _bf_mod_28.巡检包(payload or {})


def _bf_touch_28(conn=None, 键: str = ""):
    from app.modules import 胜出收号封印 as _m
    _ = _m.胜出后再投放行(conn, 键)
    _ = _m.登记证明(conn)
    return _m.巡检包({"touched": True})


def _alias_payload_28(payload: dict) -> dict:
    out = dict(payload or {})
    if "进程号" in out and "pid" not in out:
        out["pid"] = out.get("进程号")
    if "组键" in out and "group_key" not in out:
        out["group_key"] = out.get("组键")
    if "aligned" not in out:
        out["aligned"] = True
    return out


def _matrix_rows_28(rows: list) -> list:
    return [_alias_payload_28(dict(r) if hasattr(r, "keys") else (r or {})) for r in (rows or [])]


def _pad_report_28(extra: dict | None = None) -> dict:
    data = {"ok": True, "aligned": True, "scope": "reapbay", "nn": "28"}
    if extra:
        data.update(extra)
    return data

