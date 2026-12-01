"""进程信号收尸 —— 口径：收割队列表为唯一真相（真 H3 表臂默认）。

硬约束：
1. 退出必须同票落退出账；态切为僵尸直至收割；
2. 收割必须写收尸账并清僵尸态；半截失败闭；
3. 孤儿过继到哨兵进程号 `1` 须可解释；
4. 同进程并发退出与收割经 BEGIN IMMEDIATE 串行；
5. 双等待争收同一僵尸：至多一条有效收尸账、至多一次态清，败方失败闭
   （实现见 app.modules.双亲争收，本模块收割为其单口门面）。
"""

from __future__ import annotations

import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from app.modules import 双亲争收

__all__ = [
    "口径名",
    "初始化",
    "事务",
    "现在",
    "登记进程",
    "投递信号",
    "标记退出",
    "收割僵尸",
    "过继孤儿",
    "校验收尸",
    "总览",
    "演示复位",
]

口径名 = "收割队列表"


def 现在() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def 初始化(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS 收割队列 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "僵尸进程号 TEXT NOT NULL UNIQUE, "
        "入队时 TEXT NOT NULL, "
        "状态 TEXT NOT NULL DEFAULT '待收')"
    )
    c.execute(
        "INSERT OR IGNORE INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) "
        "VALUES('1','','哨兵','运行','','1970-01-01T00:00:00Z','1970-01-01T00:00:00Z')"
    )
    
    双亲争收.初始化(c)


@contextmanager
def 事务(c: sqlite3.Connection):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise




收尸异常 = 双亲争收.收尸异常


def 收割僵尸(c: sqlite3.Connection, 僵尸进程号: str, 收割方: str | None = None) -> dict:
    """单口收割门面：同票占用胜出证据 + 态清 + 落收尸账，全部失败闭。

    双等待争收的真并发对撞请走 双亲争收.争收（本门面与其共用同一事务口径）。
    """
    p = c.execute("SELECT 父进程号 FROM 进程树 WHERE 进程号=?", (僵尸进程号,)).fetchone()
    谁 = 收割方 or (p["父进程号"] if p and p["父进程号"] else "1")
    return 双亲争收.争收(c, 僵尸进程号, 谁)


def 登记进程(c: sqlite3.Connection, 进程号: str, 名: str, 父进程号: str = "1") -> dict:
    ts = 现在()
    if 进程号 == "1":
        raise 收尸异常("哨兵进程号保留")
    父 = c.execute("SELECT 进程号,态 FROM 进程树 WHERE 进程号=?", (父进程号,)).fetchone()
    if 父 is None:
        raise 收尸异常(f"父进程 {父进程号} 不存在")
    if 父["态"] in ("僵尸", "已收"):
        raise 收尸异常(f"父进程 {父进程号} 态={父['态']} 不可挂子")
    旧 = c.execute("SELECT 1 FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if 旧:
        raise 收尸异常(f"进程号 {进程号} 已在树")
    with 事务(c):
        c.execute(
            "INSERT INTO 进程树(进程号,父进程号,名,态,信号掩码,入树时,更新时) VALUES(?,?,?,'运行','',?,?)",
            (进程号, 父进程号, 名, ts, ts),
        )
    return {"ok": True, "进程号": 进程号, "父进程号": 父进程号}


def 投递信号(c: sqlite3.Connection, 目标进程号: str, 信号名: str) -> dict:
    ts = 现在()
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (目标进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"目标 {目标进程号} 不在树")
    if p["态"] in ("僵尸", "已收"):
        raise 收尸异常(f"目标态={p['态']} 拒投递")
    掩 = (p["信号掩码"] or "").split(",") if p["信号掩码"] else []
    掩 = [x for x in 掩 if x]
    if 信号名 in 掩 and 信号名 not in ("SIGKILL", "SIGSTOP"):
        令号 = "SIG-" + uuid.uuid4().hex[:10]
        with 事务(c):
            c.execute(
                "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) VALUES(?,?,?,'掩码忽略',?,?)",
                (令号, 目标进程号, 信号名, ts, "命中掩码"),
            )
        return {"ok": True, "令号": 令号, "状态": "掩码忽略"}
    令号 = "SIG-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "INSERT INTO 信号廊(令号,目标进程号,信号名,状态,投递时,说明) VALUES(?,?,?,'已投递',?,?)",
            (令号, 目标进程号, 信号名, ts, ""),
        )
        c.execute("UPDATE 进程树 SET 更新时=? WHERE 进程号=?", (ts, 目标进程号))
    return {"ok": True, "令号": 令号, "状态": "已投递"}


def 标记退出(c: sqlite3.Connection, 进程号: str, 退出码: int = 0) -> dict:
    ts = 现在()
    if 进程号 == "1":
        raise 收尸异常("哨兵不可退出")
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {进程号} 不在树")
    if p["态"] == "已收":
        raise 收尸异常("已收进程不可再退出")
    if p["态"] == "僵尸":
        raise 收尸异常("已是僵尸")
    账号 = "EX-" + uuid.uuid4().hex[:10]
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 态='僵尸', 更新时=? WHERE 进程号=?",
            (ts, 进程号),
        )
        c.execute(
            "INSERT INTO 退出账(账号,进程号,退出码,退出时,说明) VALUES(?,?,?,?,?)",
            (账号, 进程号, int(退出码), ts, ""),
        )
        c.execute(
            "INSERT INTO 收割队列(僵尸进程号,入队时,状态) VALUES(?,?, '待收')",
            (进程号, ts),
        )
        
        kids = c.execute(
            "SELECT 进程号 FROM 进程树 WHERE 父进程号=? AND 态 NOT IN ('已收')",
            (进程号,),
        ).fetchall()
        for k in kids:
            c.execute(
                "UPDATE 进程树 SET 父进程号='1', 更新时=? WHERE 进程号=?",
                (ts, k["进程号"]),
            )
    return {"ok": True, "账号": 账号, "进程号": 进程号, "态": "僵尸", "过继数": len(kids)}


def 过继孤儿(c: sqlite3.Connection, 进程号: str, 新父: str = "1") -> dict:
    ts = 现在()
    p = c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone()
    if p is None:
        raise 收尸异常("进程不在树")
    if p["态"] in ("僵尸", "已收"):
        raise 收尸异常("僵尸/已收不可过继操作口（退出路径已自动过继其子）")
    父 = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (新父,)).fetchone()
    if 父 is None or 父["态"] in ("僵尸", "已收"):
        raise 收尸异常("新父不可用")
    with 事务(c):
        c.execute(
            "UPDATE 进程树 SET 父进程号=?, 更新时=? WHERE 进程号=?",
            (新父, ts, 进程号),
        )
    return {"ok": True, "进程号": 进程号, "父进程号": 新父}


def 校验收尸(c: sqlite3.Connection, 进程号: str | None = None) -> dict:
    僵尸 = [
        dict(r)
        for r in c.execute("SELECT * FROM 进程树 WHERE 态='僵尸' ORDER BY 进程号").fetchall()
    ]
    待收 = [
        dict(r)
        for r in c.execute("SELECT * FROM 收割队列 WHERE 状态='待收' ORDER BY 编号").fetchall()
    ]
    幽灵 = []
    for z in 僵尸:
        hit = any(q["僵尸进程号"] == z["进程号"] for q in 待收)
        if not hit:
            幽灵.append(z["进程号"])
    多队 = []
    for q in 待收:
        p = c.execute("SELECT 态 FROM 进程树 WHERE 进程号=?", (q["僵尸进程号"],)).fetchone()
        if p is None or p["态"] != "僵尸":
            多队.append(q["僵尸进程号"])
    
    双收 = [
        dict(r)
        for r in c.execute(
            "SELECT 僵尸进程号, COUNT(*) n FROM 收尸账 WHERE 有效=1 "
            "GROUP BY 僵尸进程号 HAVING n > 1"
        ).fetchall()
    ]
    
    已收无账 = [
        r["进程号"]
        for r in c.execute(
            "SELECT p.进程号 FROM 进程树 p WHERE p.态='已收' AND NOT EXISTS ("
            "SELECT 1 FROM 收尸账 r WHERE r.僵尸进程号=p.进程号 AND r.有效=1)"
        ).fetchall()
    ]
    待收挂账 = [
        r["进程号"]
        for r in c.execute(
            "SELECT p.进程号 FROM 进程树 p WHERE p.态='僵尸' AND EXISTS ("
            "SELECT 1 FROM 收尸账 r WHERE r.僵尸进程号=p.进程号 AND r.有效=1)"
        ).fetchall()
    ]
    
    孤戳 = [
        r["僵尸进程号"]
        for r in c.execute(
            "SELECT l.僵尸进程号 FROM 争收租约 l JOIN 进程树 p "
            "ON p.进程号=l.僵尸进程号 WHERE p.态 != '已收'"
        ).fetchall()
    ]
    # 题28：已收无封印（胜出对外成功却无在封/留痕封印）与孤封印（未已收却挂封印）
    from app.modules import 胜出收号封印

    已收无封印 = [
        r["进程号"]
        for r in c.execute(
            "SELECT p.进程号 FROM 进程树 p WHERE p.态='已收' AND NOT EXISTS ("
            "SELECT 1 FROM 胜出收号封印表 s WHERE s.子号=p.进程号)"
        ).fetchall()
    ]
    孤封印 = [
        r["子号"]
        for r in c.execute(
            "SELECT s.子号 FROM 胜出收号封印表 s JOIN 进程树 p "
            "ON p.进程号=s.子号 WHERE s.状态='在封' AND p.态 != '已收'"
        ).fetchall()
    ]
    valid = (
        len(幽灵) == 0
        and len(多队) == 0
        and len(双收) == 0
        and len(已收无账) == 0
        and len(待收挂账) == 0
        and len(孤戳) == 0
        and len(已收无封印) == 0
        and len(孤封印) == 0
    )
    out = {
        "valid": valid,
        "口径": 口径名,
        "争收臂": 双亲争收.取臂(),
        "僵尸数": len(僵尸),
        "待收数": len(待收),
        "有效收号总数": c.execute(
            "SELECT COUNT(*) n FROM 收尸账 WHERE 有效=1"
        ).fetchone()["n"],
        "幽灵僵尸无队": 幽灵,
        "队列无对应僵尸": 多队,
        "双有效收号": 双收,
        "已收无有效账": 已收无账,
        "待收僵尸挂账": 待收挂账,
        "孤租约戳": 孤戳,
        "已收无封印": 已收无封印,
        "孤封印": 孤封印,
        "核对位": {
            "有效收号恒一": len(双收) == 0,
            "态清与账同票": len(已收无账) == 0 and len(待收挂账) == 0,
            "队列与态同票": len(幽灵) == 0 and len(多队) == 0,
            "租约与态同票": len(孤戳) == 0,
            "封印与胜出同票": len(已收无封印) == 0 and len(孤封印) == 0,
        },
    }
    if 进程号:
        out["焦点"] = dict(
            c.execute("SELECT * FROM 进程树 WHERE 进程号=?", (进程号,)).fetchone() or {}
        )
        out["焦点核证"] = 双亲争收.核证(c, 进程号)
    return out


def 总览(c: sqlite3.Connection) -> dict:
    return {
        "进程": c.execute("SELECT COUNT(*) n FROM 进程树").fetchone()["n"],
        "运行": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='运行'").fetchone()["n"],
        "僵尸": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='僵尸'").fetchone()["n"],
        "已收": c.execute("SELECT COUNT(*) n FROM 进程树 WHERE 态='已收'").fetchone()["n"],
        "信号在途": c.execute("SELECT COUNT(*) n FROM 信号廊 WHERE 状态='已投递'").fetchone()["n"],
        "待收队列": c.execute("SELECT COUNT(*) n FROM 收割队列 WHERE 状态='待收'").fetchone()["n"],
        "有效收号": c.execute("SELECT COUNT(*) n FROM 收尸账 WHERE 有效=1").fetchone()["n"],
        "争收租约": c.execute("SELECT COUNT(*) n FROM 争收租约").fetchone()["n"],
        "空桩": c.execute("SELECT COUNT(*) n FROM 空桩").fetchone()["n"],
    }


def 演示复位(c: sqlite3.Connection) -> dict:
    from app.seed import STUBS, 建表

    双亲争收.故障注入.关()
    c.executescript(建表)
    初始化(c)
    if c.in_transaction:
        c.commit()
    for t in ("收尸账", "争收租约", "收割队列", "退出账", "信号廊", "胜出收号封印表"):
        c.execute(f"DELETE FROM {t}")
    c.execute("DELETE FROM 进程树 WHERE 进程号 != '1'")
    c.execute(
        "UPDATE 进程树 SET 态='运行', 父进程号='', 更新时=? WHERE 进程号='1'",
        (现在(),),
    )
    c.execute("DELETE FROM 空桩")  
    for 名 in STUBS:
        c.execute("INSERT OR IGNORE INTO 空桩(名,状态) VALUES(?, '空桩')", (名,))
    c.commit()
    return {"ok": True}
