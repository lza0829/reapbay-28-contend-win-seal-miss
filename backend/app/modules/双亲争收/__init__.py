"""双亲争收 —— 双等待同咬一僵尸的收口模块。

口径（硬约束）：
1. 同一僵尸至多一条有效收尸账（收尸账.有效=1 部分唯一索引兜底）；
2. 同一僵尸至多一次态清（进程树 僵尸→已收 的条件 UPDATE，受影响行须恰为 1）；
3. 收割与胜出证据同票：态清、证据占用、收尸账落账在同一个 BEGIN IMMEDIATE 事务；
4. 争收失败闭：占不到唯一证据者整拒回滚，回包固定中文「争收落败」，空手不写账；
5. 抹掉证据后再收整拒：证据是占用凭证，不是状态位，缺失即拒，不得产生第二有效收号；
6. 邻僵尸证据贴来仍拒（证据与僵尸号同票核证）；
7. 半截收割（态清已占、证据未提交）整体回滚，拉起后仍是待收僵尸；
8. 前端互斥按钮不算锁——本模块不接受任何前端锁，只认真实唯一约束与条件写。

两条臂（形态可区分，夹具分册）：
- 租约戳臂（默认，名='争收租约戳臂'）：争收租约表一僵尸一戳，占用戳是胜出证据；
  抹戳后再收：原收尸账仍在，有效收号数恒为 1，再收整拒。
- 收号行臂（名='胜出收号行臂'）：收尸账的唯一有效行本身即胜出证据；
  抹行（置 有效=0）后再收：有效收号数归 0，再收整拒，永远不会变成 2。
"""

from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from contextlib import contextmanager

启用 = True
名 = "双亲争收"

__all__ = [
    "启用",
    "名",
    "租约戳臂",
    "收号行臂",
    "收尸异常",
    "争收落败",
    "初始化",
    "事务",
    "取臂",
    "设臂",
    "建僵尸",
    "争收",
    "抹证",
    "核证",
    "故障注入",
]



租约戳臂 = "争收租约戳臂"
收号行臂 = "胜出收号行臂"

_臂环境 = os.environ.get("双亲争收臂", "").strip()
_当前臂 = _臂环境 if _臂环境 in (租约戳臂, 收号行臂) else 租约戳臂
_臂锁 = threading.Lock()


争收落败 = "争收落败"


class 收尸异常(Exception):
    """争收失败闭统一异常。胜出收号封印.收尸异常继承本类。"""


def 取臂() -> str:
    return _当前臂


def 设臂(臂名: str) -> str:
    global _当前臂
    with _臂锁:
        if 臂名 not in (租约戳臂, 收号行臂):
            raise 收尸异常(f"未知争收臂: {臂名}")
        _当前臂 = 臂名
    return _当前臂




class 故障注入:
    """测试/演示用故障注入：开启后，收割在态清已占、证据未提交时抛错。

    钩子位于同一事务内部、COMMIT 之前，异常触发 ROLLBACK：
    态清、证据占用、收尸账全部回滚，拉起后该僵尸仍为待收。
    """

    _开关 = False
    _锁 = threading.Lock()

    @classmethod
    def 开(cls) -> None:
        with cls._锁:
            cls._开关 = True

    @classmethod
    def 关(cls) -> None:
        with cls._锁:
            cls._开关 = False

    @classmethod
    def 是否开(cls) -> bool:
        return cls._开关




def 初始化(c: sqlite3.Connection) -> None:
    
    列 = {r["name"] for r in c.execute("PRAGMA table_info(收尸账)").fetchall()}
    if "有效" not in 列:
        c.execute("ALTER TABLE 收尸账 ADD COLUMN 有效 INTEGER NOT NULL DEFAULT 1")
    
    
    c.execute(
        "UPDATE 收尸账 SET 有效=0 WHERE 有效=1 AND rowid NOT IN ("
        "SELECT rowid FROM ("
        "SELECT rowid, ROW_NUMBER() OVER ("
        "PARTITION BY 僵尸进程号 ORDER BY 收割时 DESC, rowid DESC) rn "
        "FROM 收尸账 WHERE 有效=1) WHERE rn=1)"
    )
    
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS 收尸账_单有效 "
        "ON 收尸账(僵尸进程号) WHERE 有效=1"
    )
    
    c.execute(
        "CREATE TABLE IF NOT EXISTS 争收租约 ("
        "僵尸进程号 TEXT PRIMARY KEY, "
        "租约戳 TEXT NOT NULL UNIQUE, "
        "胜出进程号 TEXT NOT NULL, "
        "占用时 TEXT NOT NULL)"
    )
    # 题28：胜出收号封印表与单钉部分唯一索引
    from app.modules import 胜出收号封印

    胜出收号封印.初始化(c)


@contextmanager
def 事务(c: sqlite3.Connection):
    
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.execute("COMMIT")
    except BaseException:
        c.execute("ROLLBACK")
        raise


def _现在(c: sqlite3.Connection) -> str:
    
    from app.modules.进程信号收尸 import 现在

    return 现在()


def _新号(前缀: str) -> str:
    return 前缀 + uuid.uuid4().hex[:10]




def 建僵尸(c: sqlite3.Connection, 僵尸进程号: str, 名: str = "待收僵尸") -> dict:
    """登记进程并标记退出，落一条待收僵尸（退出账/收割队列同票由主模块负责）。"""
    from app.modules import 进程信号收尸

    进程信号收尸.登记进程(c, 僵尸进程号, 名, "1")
    进程信号收尸.标记退出(c, 僵尸进程号, 0)
    return {"ok": True, "僵尸进程号": 僵尸进程号, "态": "僵尸"}




def 争收(
    c: sqlite3.Connection,
    僵尸进程号: str,
    收割方: str,
    证据收号: str | None = None,
    租约戳: str | None = None,
) -> dict:
    """双等待争收入口。成功返回胜出回包；失败闭抛 收尸异常（文案含「争收落败」）。

    证据收号/租约戳为可选的「贴证据再收」通道：
    - 与该僵尸不匹配（邻僵尸证据、空贴）→ 失败闭；
    - 缺失（抹证后再收）→ 失败闭；证据只认本模块同票占用的那一份。
    正常争收不传证据，由本事务同票占用唯一证据。

    胜出成功同票落「胜出收号封印」（题28）：封印在态清之前、同一事务内写入，
    半截掐断时随整笔回滚，不留假胜出绿；败方再投与改胜出走各自独立闸口，
    首争路径不读封印（胜出成功时封印槽必为空）。
    """
    if not 收割方:
        raise 收尸异常("收割方为空，失败闭")
    ts = _现在(c)
    with 事务(c):
        p = c.execute(
            "SELECT 进程号,态,父进程号 FROM 进程树 WHERE 进程号=?",
            (僵尸进程号,),
        ).fetchone()
        if p is None:
            raise 收尸异常(f"进程 {僵尸进程号} 不在树，失败闭")
        if p["态"] != "僵尸":

            raise 收尸异常(f"{争收落败}：僵尸 {僵尸进程号} 态={p['态']}，已无待收")
        q = c.execute(
            "SELECT 编号 FROM 收割队列 WHERE 僵尸进程号=? AND 状态='待收'",
            (僵尸进程号,),
        ).fetchone()
        if q is None:
            raise 收尸异常(f"{争收落败}：收割队列无待收行，失败闭")

        臂 = 取臂()
        if 臂 == 租约戳臂:
            回包 = _租约戳臂收(c, 僵尸进程号, 收割方, ts, 租约戳)
        else:
            回包 = _收号行臂收(c, 僵尸进程号, 收割方, ts, 证据收号)

        # 胜出成功同票落封印：半截掐断在这之后触发时，封印与态清、证据同回滚
        from app.modules import 胜出收号封印

        封 = 胜出收号封印.同票落封印(
            c,
            子号=僵尸进程号,
            胜出父号=收割方,
            收号=回包["收号"],
            ts=ts,
        )
        回包["封印号"] = 封["封印号"]
        回包["收号摘要"] = 封["收号摘要"]
        回包["封印有无"] = True

        cur = c.execute(
            "UPDATE 进程树 SET 态='已收', 更新时=? "
            "WHERE 进程号=? AND 态='僵尸'",
            (ts, 僵尸进程号),
        )
        if cur.rowcount != 1:
            raise 收尸异常(f"{争收落败}：态清受影响行={cur.rowcount}，失败闭")
        c.execute(
            "UPDATE 收割队列 SET 状态='已收' "
            "WHERE 僵尸进程号=? AND 状态='待收'",
            (僵尸进程号,),
        )

        if 故障注入.是否开():
            raise 收尸异常("故障注入：半截收割，事务回滚（态清与证据均不落）")
    return 回包


def _租约戳臂收(
    c: sqlite3.Connection,
    僵尸进程号: str,
    收割方: str,
    ts: str,
    租约戳: str | None,
) -> dict:
    """租约戳臂：同票占用争收租约戳；戳是唯一胜出证据。"""
    既有 = c.execute(
        "SELECT 租约戳,胜出进程号 FROM 争收租约 WHERE 僵尸进程号=?",
        (僵尸进程号,),
    ).fetchone()
    if 既有 is not None:
        
        if 租约戳 is not None and 租约戳 != 既有["租约戳"]:
            raise 收尸异常(f"{争收落败}：租约戳非本僵尸胜出戳，失败闭")
        raise 收尸异常(
            f"{争收落败}：僵尸 {僵尸进程号} 争收租约已由进程 {既有['胜出进程号']} 占用"
        )
    if 租约戳 is not None:
        
        raise 收尸异常(f"{争收落败}：争收租约无本僵尸戳，贴证失败闭")
    戳 = _新号("LS-")
    try:
        c.execute(
            "INSERT INTO 争收租约(僵尸进程号,租约戳,胜出进程号,占用时) VALUES(?,?,?,?)",
            (僵尸进程号, 戳, 收割方, ts),
        )
    except sqlite3.IntegrityError as e:
        
        raise 收尸异常(f"{争收落败}：租约戳占用冲突，失败闭") from e
    收号 = _落收尸账(c, 僵尸进程号, 收割方, ts)
    return {
        "ok": True,
        "胜出": True,
        "臂": 租约戳臂,
        "收号": 收号,
        "租约戳": 戳,
        "僵尸进程号": 僵尸进程号,
        "胜出进程号": 收割方,
    }


def _收号行臂收(
    c: sqlite3.Connection,
    僵尸进程号: str,
    收割方: str,
    ts: str,
    证据收号: str | None,
) -> dict:
    """收号行臂：唯一有效收尸账行本身即胜出证据，先插行占证据。"""
    既有 = c.execute(
        "SELECT 收号,收割方 FROM 收尸账 WHERE 僵尸进程号=? AND 有效=1",
        (僵尸进程号,),
    ).fetchone()
    if 既有 is not None:
        if 证据收号 is not None and 证据收号 != 既有["收号"]:
            raise 收尸异常(f"{争收落败}：收号非本僵尸胜出收号，失败闭")
        raise 收尸异常(
            f"{争收落败}：僵尸 {僵尸进程号} 有效收号已由进程 {既有['收割方']} 落账"
        )
    if 证据收号 is not None:
        
        raise 收尸异常(f"{争收落败}：本僵尸无有效收号行，贴证失败闭")
    收号 = _新号("RP-")
    try:
        c.execute(
            "INSERT INTO 收尸账(收号,僵尸进程号,收割方,收割时,说明,有效) "
            "VALUES(?,?,?,?,?,1)",
            (收号, 僵尸进程号, 收割方, ts, 收号行臂),
        )
    except sqlite3.IntegrityError as e:
        raise 收尸异常(f"{争收落败}：有效收号行冲突，失败闭") from e
    return {
        "ok": True,
        "胜出": True,
        "臂": 收号行臂,
        "收号": 收号,
        "租约戳": None,
        "僵尸进程号": 僵尸进程号,
        "胜出进程号": 收割方,
    }


def _落收尸账(
    c: sqlite3.Connection, 僵尸进程号: str, 收割方: str, ts: str
) -> str:
    收号 = _新号("RP-")
    try:
        c.execute(
            "INSERT INTO 收尸账(收号,僵尸进程号,收割方,收割时,说明,有效) "
            "VALUES(?,?,?,?,?,1)",
            (收号, 僵尸进程号, 收割方, ts, 租约戳臂),
        )
    except sqlite3.IntegrityError as e:
        raise 收尸异常(f"{争收落败}：有效收尸账冲突，禁双写收号") from e
    return 收号




def 抹证(c: sqlite3.Connection, 僵尸进程号: str) -> dict:
    """抹掉胜出证据（不改进程态、不删收尸账历史）。

    租约戳臂：删争收租约行 → 再收整拒，原有效收号仍为 1；
    收号行臂：有效行置 有效=0（留痕）→ 再收整拒，有效收号数归 0。
    两臂都保证：抹证后再收绝不会出现第二条有效收号。
    """
    with 事务(c):
        臂 = 取臂()
        if 臂 == 租约戳臂:
            cur = c.execute(
                "DELETE FROM 争收租约 WHERE 僵尸进程号=?", (僵尸进程号,)
            )
            if cur.rowcount != 1:
                raise 收尸异常("抹证失败：本僵尸无争收租约戳，失败闭")
        else:
            cur = c.execute(
                "UPDATE 收尸账 SET 有效=0 WHERE 僵尸进程号=? AND 有效=1",
                (僵尸进程号,),
            )
            if cur.rowcount != 1:
                raise 收尸异常("抹证失败：本僵尸无有效收号行，失败闭")
    return {"ok": True, "僵尸进程号": 僵尸进程号, "臂": 臂, "证据": "已抹"}




def 核证(c: sqlite3.Connection, 僵尸进程号: str) -> dict:
    """按僵尸号核证：有效收号数、胜出摘要、证据有无、核对位。"""
    p = c.execute(
        "SELECT 进程号,态,父进程号 FROM 进程树 WHERE 进程号=?",
        (僵尸进程号,),
    ).fetchone()
    if p is None:
        raise 收尸异常(f"进程 {僵尸进程号} 不在树")
    有效行 = c.execute(
        "SELECT 收号,收割方,收割时 FROM 收尸账 "
        "WHERE 僵尸进程号=? AND 有效=1 ORDER BY 收割时",
        (僵尸进程号,),
    ).fetchall()
    有效数 = len(有效行)
    租约 = c.execute(
        "SELECT 租约戳,胜出进程号,占用时 FROM 争收租约 WHERE 僵尸进程号=?",
        (僵尸进程号,),
    ).fetchone()
    队列 = c.execute(
        "SELECT 状态 FROM 收割队列 WHERE 僵尸进程号=?", (僵尸进程号,)
    ).fetchone()

    臂 = 取臂()

    # 题28：胜出收号封印核证（封印与胜出同票，再投闸只认在封封印）
    from app.modules import 胜出收号封印

    封 = 胜出收号封印.取封印(c, 僵尸进程号)
    集合 = 胜出收号封印.争收集合(c, 僵尸进程号)
    集合基数 = len(集合)
    # 胜出徽：争收集合钉一时亮，且只亮一盏（与有效收号同源）
    胜出徽 = {
        "亮": 集合基数 == 1,
        "盏数": 集合基数,
        "胜出父号": 集合[0]["收割方"] if 集合基数 == 1 else None,
        "双亮": 集合基数 > 1,
    }

    位 = {

        "有效收号恒一": 有效数 <= 1,

        "态清与账同票": (p["态"] != "已收") or (有效数 == 1),

        "待收不挂账": (p["态"] != "僵尸") or (有效数 == 0),

        "证据与臂同票": (
            (租约 is not None) if 臂 == 租约戳臂 else (有效数 == 1)
        ) or p["态"] == "僵尸",

        "队列与态同票": (队列 is not None)
        and ((队列["状态"] == "待收") == (p["态"] == "僵尸")),

        "禁双有效收号": 有效数 <= 1,
        # 题28 封印核对格
        "胜出集合钉一": 集合基数 <= 1,
        "封印与胜出同票": (p["态"] != "已收") or (封 is not None),
        "待收无封印": (p["态"] != "僵尸") or (封 is None),
        "封印与子号同票": (封 is None) or (
            封["子号"] == 僵尸进程号 and 封["收号"] in (r["收号"] for r in 集合)
        ),
        "胜出徽不双亮": 集合基数 <= 1,
    }
    位图 = 0
    for i, k in enumerate(位):
        if 位[k]:
            位图 |= 1 << i
    核对位 = {k: (1 if v else 0) for k, v in 位.items()}

    胜出 = None
    if 有效数 == 1:
        r = 有效行[0]
        胜出 = {
            "胜出进程号": r["收割方"],
            "收号": r["收号"],
            "收割时": r["收割时"],
            "租约戳": 租约["租约戳"] if 租约 else None,
        }
    return {
        "僵尸进程号": 僵尸进程号,
        "态": p["态"],
        "臂": 臂,
        "有效收号数": 有效数,
        "胜出摘要": 胜出,
        "证据有无": {
            "争收租约戳": 租约 is not None,
            "有效收号行": 有效数 >= 1,
        },
        "队列状态": 队列["状态"] if 队列 else None,
        # 题28：核证交回 子号、胜出父号、收号摘要、封印有无、胜出徽、核对格
        "子号": 僵尸进程号,
        "胜出父号": 胜出["胜出进程号"] if 胜出 else None,
        "收号摘要": 封["收号摘要"] if 封 else None,
        "封印有无": 封 is not None,
        "封印": {
            "封印号": 封["封印号"],
            "子号": 封["子号"],
            "胜出父号": 封["胜出父号"],
            "收号": 封["收号"],
            "收号摘要": 封["收号摘要"],
            "封印时": 封["封印时"],
            "状态": 封["状态"],
        }
        if 封
        else None,
        "争收集合": 集合,
        "争收集合基数": 集合基数,
        "胜出徽": 胜出徽,
        "核对位": 核对位,
        "位图": 位图,
        "valid": all(位.values()),
    }

