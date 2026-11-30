"""双亲争收测试 —— 两臂全跑（争收租约戳臂 / 胜出收号行臂）。

争收湾指纹（每条都有断言盯着）：
- 真双线程对撞，禁止单线程连调两次假装争收；
- 败方空手，回包文案固定含「争收落败」；
- 有效收号长度恒一（每僵尸 ≤1），禁双写收号；
- 邻僵尸证据贴来仍待收；
- 清态只许一次；半截收割回滚后拉起仍为待收僵尸。
"""

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path

os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="reapbay-reap-"))

from app import seed
from app.db import 连接, 预置目录
from app.modules import 双亲争收, 进程信号收尸, 等待半截收割, 僵尸挂账


class 争收基座(unittest.TestCase):
    臂 = 双亲争收.租约戳臂

    def setUp(self):
        c = 连接()
        进程信号收尸.演示复位(c)
        c.close()
        双亲争收.设臂(self.臂)
        等待半截收割.关半截()

    def tearDown(self):
        等待半截收割.关半截()

    

    def _备尸(self, pid):
        c = 连接()
        try:
            双亲争收.建僵尸(c, pid)
        finally:
            c.close()

    def _核(self, pid):
        c = 连接()
        try:
            return 双亲争收.核证(c, pid)
        finally:
            c.close()

    def _有效数(self, pid):
        c = 连接()
        try:
            return 僵尸挂账.有效收号数(c, pid)
        finally:
            c.close()

    def _态(self, pid):
        c = 连接()
        try:
            return c.execute(
                "SELECT 态 FROM 进程树 WHERE 进程号=?", (pid,)
            ).fetchone()["态"]
        finally:
            c.close()

    def _真双线程对撞(self, pid, 甲="9001", 乙="9002"):
        """两个等待方各持独立连接、屏障后同时争收——这是真双线程，不是连调。"""
        桶 = {}
        障 = threading.Barrier(2, timeout=10)
        线程名 = []

        def 等待方(键, 收割方):
            线程名.append(threading.current_thread().name)
            c = 连接()
            try:
                障.wait()
                桶[键] = ("胜", 双亲争收.争收(c, pid, 收割方))
            except 双亲争收.收尸异常 as e:
                桶[键] = ("败", str(e))
            finally:
                c.close()

        t1 = threading.Thread(target=等待方, args=("甲", 甲), name="等待方甲")
        t2 = threading.Thread(target=等待方, args=("乙", 乙), name="等待方乙")
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        return 桶, 线程名

    

    def test_单口收割_有效收号恒一(self):
        self._备尸("710")
        c = 连接()
        try:
            回 = 双亲争收.争收(c, "710", "9001")
        finally:
            c.close()
        self.assertTrue(回["胜出"])
        self.assertEqual(回["臂"], self.臂)
        核 = self._核("710")
        self.assertEqual(核["有效收号数"], 1)  
        self.assertEqual(核["态"], "已收")
        self.assertTrue(核["valid"])
        self.assertEqual(核["胜出摘要"]["胜出进程号"], "9001")

    def test_真双线程对撞_单胜出败方空手(self):
        self._备尸("711")
        桶, 线程名 = self._真双线程对撞("711")
        
        self.assertEqual(len(set(线程名)), 2)
        结局 = {k: v[0] for k, v in 桶.items()}
        self.assertEqual(sorted(结局.values()), ["胜", "败"])
        败文 = [v[1] for k, v in 桶.items() if v[0] == "败"][0]
        self.assertIn(双亲争收.争收落败, 败文)  
        核 = self._核("711")
        self.assertEqual(核["有效收号数"], 1)  
        self.assertEqual(self._有效数("711"), 1)
        self.assertEqual(核["态"], "已收")
        self.assertTrue(核["valid"])
        
        c = 连接()
        try:
            n = c.execute(
                "SELECT COUNT(*) n FROM 收尸账 WHERE 僵尸进程号='711'"
            ).fetchone()["n"]
        finally:
            c.close()
        self.assertEqual(n, 1)

    

    def test_抹证后再双等_不出第二有效收号(self):
        self._备尸("712")
        c = 连接()
        try:
            双亲争收.争收(c, "712", "9001")  
        finally:
            c.close()
        self.assertEqual(self._有效数("712"), 1)
        c = 连接()
        try:
            双亲争收.抹证(c, "712")  
        finally:
            c.close()

        if self.臂 == 双亲争收.租约戳臂:
            
            self.assertEqual(self._有效数("712"), 1)
            核 = self._核("712")
            self.assertFalse(核["证据有无"]["争收租约戳"])
        else:
            
            self.assertEqual(self._有效数("712"), 0)
            核 = self._核("712")
            self.assertFalse(核["证据有无"]["有效收号行"])

        
        for 收割方 in ("9001", "9002"):
            c = 连接()
            try:
                with self.assertRaises(双亲争收.收尸异常) as ctx:
                    双亲争收.争收(c, "712", 收割方)
                self.assertIn(双亲争收.争收落败, str(ctx.exception))
            finally:
                c.close()
        核 = self._核("712")
        self.assertLessEqual(核["有效收号数"], 1)  
        self.assertNotEqual(核["有效收号数"], 2)
        self.assertEqual(self._态("712"), "已收")  

    

    def test_邻僵尸证据贴来_仍待收(self):
        self._备尸("711")
        self._备尸("713")
        c = 连接()
        try:
            胜 = 双亲争收.争收(c, "711", "9001")
        finally:
            c.close()
        
        c = 连接()
        try:
            if self.臂 == 双亲争收.租约戳臂:
                贴 = {"租约戳": 胜["租约戳"]}
            else:
                贴 = {"证据收号": 胜["收号"]}
            with self.assertRaises(双亲争收.收尸异常) as ctx:
                双亲争收.争收(c, "713", "9002", **贴)
            self.assertIn(双亲争收.争收落败, str(ctx.exception))
        finally:
            c.close()
        核 = self._核("713")
        self.assertEqual(核["态"], "僵尸")  
        self.assertEqual(核["有效收号数"], 0)
        self.assertEqual(核["队列状态"], "待收")

    

    def test_半截收割_回滚后仍待收(self):
        self._备尸("714")
        c = 连接()
        try:
            with self.assertRaises(双亲争收.收尸异常):
                等待半截收割.半截争收(c, "714", "9001")
            
        finally:
            c.close()
        核 = self._核("714")
        self.assertEqual(核["态"], "僵尸")  
        self.assertEqual(核["队列状态"], "待收")
        self.assertEqual(核["有效收号数"], 0)  
        c = 连接()
        try:
            n = c.execute("SELECT COUNT(*) n FROM 争收租约").fetchone()["n"]
        finally:
            c.close()
        self.assertEqual(n, 0)
        
        c = 连接()
        try:
            回 = 双亲争收.争收(c, "714", "9001")
            self.assertTrue(回["胜出"])
        finally:
            c.close()
        self.assertEqual(self._有效数("714"), 1)

    

    def test_库层部分唯一索引_禁双有效收号(self):
        import sqlite3

        self._备尸("715")
        c = 连接()
        try:
            c.execute("BEGIN IMMEDIATE")
            c.execute(
                "INSERT INTO 收尸账(收号,僵尸进程号,收割方,收割时,有效) "
                "VALUES('RP-a','715','9001','t',1)"
            )
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(
                    "INSERT INTO 收尸账(收号,僵尸进程号,收割方,收割时,有效) "
                    "VALUES('RP-b','715','9002','t',1)"  
                )
            c.execute("ROLLBACK")
        finally:
            c.close()
        self.assertEqual(self._有效数("715"), 0)
        
        c = 连接()
        try:
            双亲争收.争收(c, "715", "9001")
        finally:
            c.close()
        self.assertEqual(self._有效数("715"), 1)

    

    def test_校验收尸_核对位全绿(self):
        self._备尸("716")
        c = 连接()
        try:
            双亲争收.争收(c, "716", "9001")
            v = 进程信号收尸.校验收尸(c, "716")
        finally:
            c.close()
        self.assertTrue(v["valid"])
        self.assertEqual(v["争收臂"], self.臂)
        self.assertEqual(v["双有效收号"], [])
        self.assertTrue(all(v["核对位"].values()))

    

    def test_旧收割入口_二次收割失败闭不冒泡(self):
        self._备尸("717")
        c = 连接()
        try:
            回 = 进程信号收尸.收割僵尸(c, "717")  
            self.assertTrue(回["胜出"])
            with self.assertRaises(进程信号收尸.收尸异常) as ctx:
                进程信号收尸.收割僵尸(c, "717")
            
            self.assertIs(
                type(ctx.exception), 进程信号收尸.收尸异常
            )
            self.assertIn(双亲争收.争收落败, str(ctx.exception))
        finally:
            c.close()
        self.assertEqual(self._有效数("717"), 1)


class 租约戳臂测试(争收基座):
    臂 = 双亲争收.租约戳臂

    def test_抹证只删戳_账留痕(self):
        self._备尸("720")
        c = 连接()
        try:
            双亲争收.争收(c, "720", "9001")
            双亲争收.抹证(c, "720")
            账 = c.execute(
                "SELECT 有效 FROM 收尸账 WHERE 僵尸进程号='720'"
            ).fetchall()
            戳 = c.execute(
                "SELECT 1 FROM 争收租约 WHERE 僵尸进程号='720'"
            ).fetchone()
        finally:
            c.close()
        self.assertEqual([r["有效"] for r in 账], [1])  
        self.assertIsNone(戳)  


class 收号行臂测试(争收基座):
    臂 = 双亲争收.收号行臂

    def test_抹证置零_行留痕(self):
        self._备尸("820")
        c = 连接()
        try:
            双亲争收.争收(c, "820", "9101")
            双亲争收.抹证(c, "820")
            账 = c.execute(
                "SELECT 有效 FROM 收尸账 WHERE 僵尸进程号='820'"
            ).fetchall()
        finally:
            c.close()
        self.assertEqual([r["有效"] for r in 账], [0])  

    def test_两臂形态可区分(self):
        
        self._备尸("821")
        c = 连接()
        try:
            回 = 双亲争收.争收(c, "821", "9101")
            self.assertIsNone(回["租约戳"])  
            核 = 双亲争收.核证(c, "821")
        finally:
            c.close()
        self.assertFalse(核["证据有无"]["争收租约戳"])
        self.assertTrue(核["证据有无"]["有效收号行"])


class 夹具册测试(unittest.TestCase):
    """夹具分放胜出行册与租约戳册，且与当前实现口径一一对应。"""

    def setUp(self):
        self.册目录 = 预置目录 / "争收"

    def _读(self, 名):
        return json.loads((self.册目录 / 名).read_text(encoding="utf-8"))

    def test_两册分放且臂名正确(self):
        租 = self._读("争收租约戳册.json")
        行 = self._读("胜出收号行册.json")
        self.assertEqual(租["臂"], 双亲争收.租约戳臂)
        self.assertEqual(行["臂"], 双亲争收.收号行臂)
        for 册 in (租, 行):
            编号 = [u["编号"] for u in 册["用例"]]
            
            self.assertTrue(any("单口" in x for x in 编号))
            self.assertTrue(any("对撞" in x for x in 编号))
            self.assertTrue(any("抹证双等" in x for x in 编号))
            self.assertTrue(any("邻证" in x for x in 编号))
            self.assertTrue(any("半截" in x for x in 编号))
            
            抹 = next(u for u in 册["用例"] if "抹证双等" in u["编号"])
            self.assertIn("禁第二有效收号", 抹["期望"])


if __name__ == "__main__":
    unittest.main()
