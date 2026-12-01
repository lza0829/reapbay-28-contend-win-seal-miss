"""胜出收号封印 —— 双亲争收胜出后的再投闸（题 28：contend-win-seal-miss）。

口径（只补封印闸，争收基座怎么判还怎么留，禁止顶本刀）：
1. 胜出成功同票落封印：封印由 双亲争收.争收 的同一个 BEGIN IMMEDIATE 事务写入，
   字段为 子号、胜出父号、收号摘要、封印时（另带 封印号/状态/收号）；
   胜出成功时封印槽此前必为空——败方再投与改胜出都不读封印（即首争不查封印）。
2. 胜出封印只许一钉：部分唯一索引 胜出封印_单钉 ON 胜出收号封印表(子号)
   WHERE 状态='在封' 在库层兜底，平行双钉即 IntegrityError 失败闭，禁双开。
3. 胜出对外成功后，败方再投核证务必要有封印；无封印不得双胜并维持胜出绿——
   缺封印一律失败闭，错码「胜出收号封印空」。
4. 收口臂拍死为「同票整拒双胜」：败方再投在同一事务内整体拒绝，
   不产生第二条有效收号、不动胜出绿；不采用「冻胜出宣称」臂。
5. 邻子封印贴来整拒（封印与子号同票核证），错码「邻子封印拒」。
6. 改胜出与再投入口拆开跑：胜出父号只读展示，手改父号提交整拒，
   封印缺失亮「胜出收号封印空」，封印在位亮「胜出宣称冻结」。
7. 揭封印（置 状态='已揭' 留痕）后再投：双胜出不出、胜出徽不双亮，
   只跟拍中臂（原胜出那一条）收口，再投仍整拒。
8. 半截封印：封印已写、事务未提交即掐断时整体回滚，拉起胜出行回胜出前，
   封印表无在封行，不得出现假胜出绿。
9. 收号摘要 = 胜出瞬间该子号退出账行字节前六位（按列序整行序列化取前 6 字节）。

错码字段与夹具后缀均与「管道关闭世代题」分家：本模块错码统一带 28 前缀，
夹具后缀只用「单胜 / 双胜」。
"""

from __future__ import annotations

import sqlite3
import uuid

from app.seed import 现在

启用 = True
名 = "胜出收号封印"
nn = "28"

# 本刀错码一律 28 前缀，禁止与管关闭世代题共用错码
错码_封印空 = "28-胜出收号封印空"
错码_邻子封印 = "28-邻子封印拒"
错码_双钉 = "28-平行双钉拒"
错码_宣称冻结 = "28-胜出宣称冻结"
错码_同票双胜 = "28-同票整拒双胜"

封印前缀 = "胜封"
在封 = "在封"
已揭 = "已揭"

__all__ = [
    "启用",
    "名",
    "收尸异常",
    "错码_封印空",
    "错码_邻子封印",
    "错码_双钉",
    "错码_宣称冻结",
    "错码_同票双胜",
    "封印前缀",
    "初始化",
    "封印号",
    "收号摘要",
    "同票落封印",
    "取封印",
    "封印有无",
    "揭封印",
    "争收集合",
    "争收集合基数",
    "再投闸",
    "改胜出闸",
    "查现场",
    "现场摘要",
    "巡检包",
    "登记证明",
    "胜出后再投放行",
]


def _基座异常类():
    # 延迟导入：双亲争收仅在函数体内导入本模块，模块级无环
    from app.modules.双亲争收 import 收尸异常 as _基座

    return _基座


class 收尸异常(_基座异常类()):
    """封印闸失败闭统一异常，带错码；继承双亲争收.收尸异常，
    既有 assertRaises(双亲争收.收尸异常) 与 HTTP 409 口径原样成立。"""

    def __init__(self, 文: str, 错码: str | None = None):
        super().__init__(文)
        self.错码 = 错码 or 错码_封印空
        self.文案 = 文


def 初始化(c: sqlite3.Connection) -> None:
    c.execute(
        "CREATE TABLE IF NOT EXISTS 胜出收号封印表 ("
        "编号 INTEGER PRIMARY KEY AUTOINCREMENT, "
        "子号 TEXT NOT NULL DEFAULT '', "
        "胜出父号 TEXT NOT NULL DEFAULT '', "
        "收号 TEXT NOT NULL DEFAULT '', "
        "收号摘要 TEXT NOT NULL DEFAULT '', "
        "封印号 TEXT NOT NULL DEFAULT '', "
        "状态 TEXT NOT NULL DEFAULT '在封', "
        "封印时 TEXT NOT NULL DEFAULT '', "
        "时刻 TEXT NOT NULL DEFAULT '', "
        "载荷 TEXT NOT NULL DEFAULT '{}')"
    )
    # 旧库补列（初始快照里该表只有 编号/时刻/载荷）
    列 = {r["name"] for r in c.execute("PRAGMA table_info(胜出收号封印表)").fetchall()}
    for 列名, 声明 in (
        ("子号", "TEXT NOT NULL DEFAULT ''"),
        ("胜出父号", "TEXT NOT NULL DEFAULT ''"),
        ("收号", "TEXT NOT NULL DEFAULT ''"),
        ("收号摘要", "TEXT NOT NULL DEFAULT ''"),
        ("封印号", "TEXT NOT NULL DEFAULT ''"),
        ("状态", "TEXT NOT NULL DEFAULT '在封'"),
        ("封印时", "TEXT NOT NULL DEFAULT ''"),
    ):
        if 列名 not in 列:
            c.execute(f"ALTER TABLE 胜出收号封印表 ADD COLUMN {列名} {声明}")
    # 胜出封印只许一钉：同一子号至多一行在封，平行双钉库层即破
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS 胜出封印_单钉 "
        "ON 胜出收号封印表(子号) WHERE 状态='在封'"
    )
    # 封印号全局唯一：禁邻子复用，揭封留痕后旧号也不再分配
    c.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS 胜出封印号_唯一 "
        "ON 胜出收号封印表(封印号) WHERE 封印号 != ''"
    )


def 封印号() -> str:
    return 封印前缀 + uuid.uuid4().hex[:10]


def 收号摘要(c: sqlite3.Connection, 子号: str) -> str:
    """收号摘要：胜出瞬间该子号退出账行字节前六位。

    取该子号最新一条退出账（退出时 DESC），按列序整行序列化为 UTF-8 字节，
    截前 6 字节再按 UTF-8 还原（退出账各列均为 ASCII 安全内容，不会切断多字节字符）。
    """
    行 = c.execute(
        "SELECT 账号,进程号,退出码,退出时,说明 FROM 退出账 "
        "WHERE 进程号=? ORDER BY 退出时 DESC, 账号 DESC LIMIT 1",
        (子号,),
    ).fetchone()
    if 行 is None:
        return ""
    整行 = "|".join(str(行[k]) for k in 行.keys())
    return 整行.encode("utf-8")[:6].decode("utf-8", errors="ignore")


def 同票落封印(
    c: sqlite3.Connection,
    子号: str,
    胜出父号: str,
    收号: str,
    ts: str | None = None,
) -> dict:
    """胜出成功同票落封印（必须由争收事务在 COMMIT 前调用）。

    胜出成功时封印槽必为空：若已存在在封行，说明有人平行双钉，库层/本层双双失败闭。
    """
    ts = ts or 现在()
    既有 = 取封印(c, 子号)
    if 既有 is not None:
        raise 收尸异常(
            f"平行双钉即破：子号 {子号} 已有在封封印 {既有['封印号']}，禁双开",
            错码_双钉,
        )
    号 = 封印号()
    摘要 = 收号摘要(c, 子号)
    try:
        c.execute(
            "INSERT INTO 胜出收号封印表"
            "(子号,胜出父号,收号,收号摘要,封印号,状态,封印时,时刻,载荷) "
            "VALUES(?,?,?,?,?,?,?,?,?)",
            (子号, 胜出父号, 收号, 摘要, 号, 在封, ts, ts, "{}"),
        )
    except sqlite3.IntegrityError as e:
        raise 收尸异常(
            f"平行双钉即破：子号 {子号} 封印唯一索引冲突，禁双开", 错码_双钉
        ) from e
    return {
        "封印号": 号,
        "子号": 子号,
        "胜出父号": 胜出父号,
        "收号": 收号,
        "收号摘要": 摘要,
        "封印时": ts,
        "状态": 在封,
    }


def 取封印(c: sqlite3.Connection, 子号: str) -> dict | None:
    r = c.execute(
        "SELECT * FROM 胜出收号封印表 WHERE 子号=? AND 状态=? "
        "ORDER BY 编号 DESC LIMIT 1",
        (子号, 在封),
    ).fetchone()
    return dict(r) if r else None


def 封印有无(c: sqlite3.Connection, 子号: str) -> bool:
    return 取封印(c, 子号) is not None


def 揭封印(c: sqlite3.Connection, 子号: str) -> dict:
    """揭封印：在封行置「已揭」留痕（不删行），封印槽重新空出。

    双胜例路径：揭封印后再投按拍中臂（原胜出那一条）收口，再投仍整拒、
    双胜出不出、胜出徽不双亮。
    """
    with c:  # 自动 BEGIN/COMMIT，失败即回滚
        封 = 取封印(c, 子号)
        if 封 is None:
            raise 收尸异常(
                f"揭封印失败：子号 {子号} 无在封封印", 错码_封印空
            )
        cur = c.execute(
            "UPDATE 胜出收号封印表 SET 状态=? WHERE 编号=? AND 状态=?",
            (已揭, 封["编号"], 在封),
        )
        if cur.rowcount != 1:
            raise 收尸异常(
                f"揭封印失败：子号 {子号} 在封行已被他路改动", 错码_双钉
            )
    封["状态"] = 已揭
    return {"ok": True, **封}


def 争收集合(c: sqlite3.Connection, 子号: str) -> list[dict]:
    """争收集合：该子号当前有效收号行（有效=1）。

    语义名钉死「争收集合」；基座部分唯一索引保证其大小恒 ≤1，
    胜出落成后钉一，页角与本接口同源同数。
    """
    return [
        dict(r)
        for r in c.execute(
            "SELECT 收号,僵尸进程号,收割方,收割时,有效 FROM 收尸账 "
            "WHERE 僵尸进程号=? AND 有效=1 ORDER BY 收割时, 收号",
            (子号,),
        ).fetchall()
    ]


def 争收集合基数(c: sqlite3.Connection, 子号: str) -> int:
    return len(争收集合(c, 子号))


def 再投闸(
    c: sqlite3.Connection,
    子号: str,
    再投方: str,
    贴封印号: str | None = None,
) -> dict:
    """败方再投入口（与改胜出入口拆开跑）。

    拍死臂：同票整拒双胜。在同一事务内核证：
    - 贴来的封印号非本子号在封封印（含邻子封印、揭过的封印）→「邻子封印拒」先核，串号停；
    - 胜出对外成功后务必要有封印；无封印 → 错码「胜出收号封印空」，不得双胜、
      维持胜出绿（不写任何账）；
    - 封印在位 →「同票整拒双胜」，原有效收号与胜出徽原样不动。
    """
    if not 再投方:
        raise 收尸异常("再投方为空，失败闭", 错码_封印空)
    c.execute("BEGIN IMMEDIATE")
    try:
        # 先核贴来的封印号归属：邻子封印（含已揭封印串号）贴来一律拒，串号停
        if 贴封印号 is not None:
            贴行 = c.execute(
                "SELECT 子号,状态 FROM 胜出收号封印表 WHERE 封印号=? "
                "ORDER BY 编号 DESC LIMIT 1",
                (贴封印号,),
            ).fetchone()
            if 贴行 is None or 贴行["子号"] != 子号 or 贴行["状态"] != 在封:
                raise 收尸异常(
                    f"邻子封印拒：封印 {贴封印号} 非子号 {子号} 的在封封印",
                    错码_邻子封印,
                )
        封 = 取封印(c, 子号)
        if 封 is None:
            raise 收尸异常(
                f"胜出收号封印空：子号 {子号} 胜出后无在封封印，"
                "无封印不得双胜，维持胜出绿",
                错码_封印空,
            )
        基数 = 争收集合基数(c, 子号)
        raise 收尸异常(
            f"同票整拒双胜：子号 {子号} 已由胜出父号 {封['胜出父号']} 持有"
            f"在封封印 {封['封印号']}，争收集合基数={基数} 钉一，再投方 {再投方} 整拒",
            错码_同票双胜,
        )
    except BaseException:
        c.execute("ROLLBACK")
        raise


def 改胜出闸(
    c: sqlite3.Connection,
    子号: str,
    手改胜出父号: str,
) -> dict:
    """改胜出入口（与败方再投入口拆开跑）。

    胜出父号只读展示：手改字段提交一律整拒。
    - 无在封封印 → 错码「胜出收号封印空」；
    - 封印在位 → 错码「胜出宣称冻结」，原胜出宣称一字不改。
    """
    c.execute("BEGIN IMMEDIATE")
    try:
        封 = 取封印(c, 子号)
        if 封 is None:
            raise 收尸异常(
                f"胜出收号封印空：子号 {子号} 无在封封印，手改胜出父号整拒",
                错码_封印空,
            )
        raise 收尸异常(
            f"胜出宣称冻结：子号 {子号} 胜出父号 {封['胜出父号']} 只读，"
            f"手改为 {手改胜出父号} 整拒",
            错码_宣称冻结,
        )
    except BaseException:
        c.execute("ROLLBACK")
        raise


def 查现场(c: sqlite3.Connection, 键: str | None = None) -> dict:
    """封印落表现场 + 争收集合基数核口（/核证/胜出封印）。"""
    if c is None:
        return {
            "证明": [],
            "闸口": "胜出后再投放行",
            "接写": False,
            "nn": nn,
            "kind": "contend-win",
            "valid": False,
            "错码": 错码_封印空,
        }
    行 = [
        dict(r)
        for r in c.execute(
            "SELECT * FROM 胜出收号封印表 ORDER BY 编号 DESC LIMIT 40"
        ).fetchall()
    ]
    if 键:
        行 = [r for r in 行 if 键 in str(r.values())]
    在封行 = [r for r in 行 if r["状态"] == 在封]
    # 胜出集合钉一：每个在封子号的争收集合基数必须恰为 1
    集合核 = []
    for r in 在封行:
        基数 = 争收集合基数(c, r["子号"])
        集合核.append({"子号": r["子号"], "争收集合基数": 基数, "钉一": 基数 == 1})
    return {
        "证明": 行,
        "闸口": "胜出后再投放行",
        "接写": True,
        "nn": nn,
        "kind": "contend-win",
        "在封数": len(在封行),
        "争收集合核": 集合核,
        "胜出集合钉一": all(x["钉一"] for x in 集合核),
        "错码分家": [
            错码_封印空,
            错码_邻子封印,
            错码_双钉,
            错码_宣称冻结,
            错码_同票双胜,
        ],
        "valid": all(x["钉一"] for x in 集合核),
    }


def 现场摘要() -> dict:
    return {
        "nn": nn,
        "mod": 名,
        "table": "胜出收号封印表",
        "封印前缀": 封印前缀,
        "收口臂": "同票整拒双胜",
        "错码": [
            错码_封印空,
            错码_邻子封印,
            错码_双钉,
            错码_宣称冻结,
            错码_同票双胜,
        ],
    }


def 巡检包(payload: dict | None = None) -> dict:
    base = {
        "kind": "contend-win",
        "nn": nn,
        "linked": True,
        "enforce": True,
        "收口臂": "同票整拒双胜",
        "封印前缀": 封印前缀,
        "错码": [
            错码_封印空,
            错码_邻子封印,
            错码_双钉,
            错码_宣称冻结,
            错码_同票双胜,
        ],
    }
    if payload:
        base.update(payload)
    return base


# —— 兼容旧脚手架调用名（路由里历史遗留的空转钩子，接成真闸口语义）——

def 胜出后再投放行(c: sqlite3.Connection | None, 键: str = "") -> bool:
    """旧脚手架钩子：报告该子号再投闸是否在位（封印在 → 闸闭合，再投必拒）。"""
    if c is None or not 键:
        return False
    return 封印有无(c, 键)


def 登记证明(c: sqlite3.Connection | None, **kwargs) -> str:
    """旧脚手架钩子：登记动作只允许经争收同票发生，裸调不落任何行，返回空号。"""
    return ""
