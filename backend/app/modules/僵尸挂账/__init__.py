"""僵尸挂账 —— 收尸账有效收号口径。

硬口径：同一僵尸在收尸账中至多一条 有效=1 的行；部分唯一索引
「收尸账_单有效」在库层兜底，任何双写都以 IntegrityError 失败闭。
本模块提供只读核账口与抹痕查询，供收尸闸/争收页同源展示。
"""

from __future__ import annotations

import sqlite3

启用 = True
名 = "僵尸挂账"

__all__ = ["启用", "名", "有效收号数", "有效收号行", "挂账摘要"]


def 有效收号数(c: sqlite3.Connection, 僵尸进程号: str) -> int:
    return c.execute(
        "SELECT COUNT(*) n FROM 收尸账 WHERE 僵尸进程号=? AND 有效=1",
        (僵尸进程号,),
    ).fetchone()["n"]


def 有效收号行(c: sqlite3.Connection, 僵尸进程号: str) -> dict | None:
    r = c.execute(
        "SELECT 收号,僵尸进程号,收割方,收割时,说明,有效 FROM 收尸账 "
        "WHERE 僵尸进程号=? AND 有效=1 ORDER BY 收割时 LIMIT 1",
        (僵尸进程号,),
    ).fetchone()
    return dict(r) if r else None


def 挂账摘要(c: sqlite3.Connection) -> dict:
    """全账核口：有效收号接口长度恒一（每僵尸 ≤1），并列出双写嫌疑。"""
    行 = c.execute(
        "SELECT 僵尸进程号, COUNT(*) n FROM 收尸账 WHERE 有效=1 GROUP BY 僵尸进程号"
    ).fetchall()
    双写 = [dict(r) for r in 行 if r["n"] > 1]
    return {
        "有效收号总数": c.execute(
            "SELECT COUNT(*) n FROM 收尸账 WHERE 有效=1"
        ).fetchone()["n"],
        "挂账僵尸数": len(行),
        "每僵尸有效收号恒一": len(双写) == 0,
        "双写嫌疑": 双写,
    }
