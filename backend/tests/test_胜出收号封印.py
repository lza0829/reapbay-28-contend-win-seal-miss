"""胜出收号封印测试（题28：contend-win-seal-miss）。

走查口径（每条都有断言盯着，两臂全跑）：
- 胜出后争收集合钉一且封印有；封印号前缀「胜封」，只许一钉，平行双钉即破；
- 单胜例路径：胜出后败方再投——同票整拒双胜，无封印错码「胜出收号封印空」
  只在封印真缺位时亮，胜出绿维持；
- 双胜例路径：揭封印后再投——双胜出不出、胜出徽不双亮，只跟拍中臂收口；
- 手改胜出父号整拒（无封印亮封印空，有封印亮宣称冻结），胜出父号只读；
- 邻子封印贴甲时甲胜出行停胜出后（邻子封印拒，串号停）；
- 半截封印拉起禁假胜出绿（封印已写未提交掐断 → 整笔回滚，回胜出前水位）；
- 收号摘要 == 胜出瞬间退出账字节前六位；
- 争收集合接口语义名与页角同源，基数钉一不可跳二。

错码字段与管关闭世代题分家：全部带「28-」前缀；夹具后缀只用「单胜/双胜」。
"""

import json
import os
import tempfile
import threading
import unittest

os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="reapbay-seal-"))

from app.db import 连接, 预置目录
from app.modules import (
    双亲争收,
    胜出收号封印 as 封印,
    进程信号收尸,
    等待半截收割,
    僵尸挂账,
)


class 封印基座(unittest.TestCase):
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

    def _争收(self, pid, 收割方):
        c = 连接()
        try:
            return 双亲争收.争收(c, pid, 收割方)
        finally:
            c.close()

    def _核(self, pid):
        c = 连接()
        try:
            return 双亲争收.核证(c, pid)
        finally:
            c.close()

    def _封印行(self, pid):
        c = 连接()
        try:
            return 封印.取封印(c, pid)
        finally:
            c.close()

    def _在封数(self):
        c = 连接()
        try:
            return c.execute(
                "SELECT COUNT(*) n FROM 胜出收号封印表 WHERE 状态='在封'"
            ).fetchone()["n"]
        finally:
            c.close()

    def _有效数(self, pid):
        c = 连接()
        try:
            return 僵尸挂账.有效收号数(c, pid)
        finally:
            c.close()

    def _退出账行(self, pid):
        c = 连接()
        try:
            return dict(
                c.execute(
                    "SELECT * FROM 退出账 WHERE 进程号=? "
                    "ORDER BY 退出时 DESC, 账号 DESC LIMIT 1",
                    (pid,),
                ).fetchone()
            )
        finally:
            c.close()

    def _真双线程再投对撞(self, pid, 败方="9002"):
        """败方再投对撞须双线程：两线程各持独立连接打再投闸。"""
        桶 = {}
        障 = threading.Barrier(2, timeout=10)
        线程名 = []

        def 再投(键, 方):
            线程名.append(threading.current_thread().name)
            c = 连接()
            try:
                障.wait()
                封印.再投闸(c, pid, 方)
                桶[键] = ("通", None)
            except 封印.收尸异常 as e:
                桶[键] = ("拒", e)
            finally:
                c.close()

        t1 = threading.Thread(target=再投, args=("甲", 败方), name="再投甲")
        t2 = threading.Thread(target=再投, args=("乙", 败方), name="再投乙")
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        return 桶, 线程名

    # —— 单胜例路径：胜出后败方再投 ——

    def test_单胜_胜出后集合钉一封印在_前缀胜封(self):
        self._备尸("730")
        回 = self._争收("730", "9001")
        self.assertTrue(回["胜出"])
        self.assertTrue(回["封印有无"])
        self.assertTrue(回["封印号"].startswith(封印.封印前缀))
        self.assertEqual(回["封印号"][:2], "胜封")
        封 = self._封印行("730")
        self.assertIsNotNone(封)
        self.assertEqual(封["子号"], "730")
        self.assertEqual(封["胜出父号"], "9001")
        self.assertEqual(封["收号"], 回["收号"])
        self.assertEqual(封["状态"], "在封")
        核 = self._核("730")
        # 断言脚本「胜出集合钉一」钉基数一
        self.assertEqual(核["争收集合基数"], 1)
        self.assertEqual(len(核["争收集合"]), 1)
        self.assertTrue(核["核对位"]["胜出集合钉一"])
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertEqual(核["胜出徽"]["盏数"], 1)
        self.assertTrue(核["封印有无"])
        self.assertTrue(核["valid"])
        self.assertEqual(self._有效数("730"), 1)

    def test_单胜_败方再投_同票整拒双胜_维持胜出绿(self):
        self._备尸("731")
        胜 = self._争收("731", "9001")
        for 方 in ("9001", "9002"):
            c = 连接()
            try:
                with self.assertRaises(封印.收尸异常) as ctx:
                    封印.再投闸(c, "731", 方)
                self.assertEqual(ctx.exception.错码, 封印.错码_同票双胜)
                self.assertIsInstance(ctx.exception, 双亲争收.收尸异常)
            finally:
                c.close()
        核 = self._核("731")
        self.assertEqual(核["争收集合基数"], 1)  # 集合钉一不可跳二
        self.assertNotEqual(核["争收集合基数"], 2)
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertEqual(核["胜出父号"], "9001")
        self.assertTrue(核["封印有无"])
        self.assertEqual(self._有效数("731"), 1)
        # 封印仍是原来那一枚
        self.assertEqual(self._封印行("731")["封印号"], 胜["封印号"])

    def test_单胜_败方再投对撞_双线程均拒不双亮(self):
        self._备尸("732")
        self._争收("732", "9001")
        桶, 线程名 = self._真双线程再投对撞("732")
        self.assertEqual(len(set(线程名)), 2)  # 须双线程
        self.assertTrue(all(v[0] == "拒" for v in 桶.values()))
        self.assertTrue(
            all(v[1].错码 == 封印.错码_同票双胜 for v in 桶.values())
        )
        核 = self._核("732")
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertEqual(self._在封数(), 1)

    def test_双父同争_败方再投不得双亮(self):
        self._备尸("733")
        桶 = {}
        障 = threading.Barrier(2, timeout=10)

        def 等待方(键, 方):
            c = 连接()
            try:
                障.wait()
                桶[键] = ("胜", 双亲争收.争收(c, "733", 方))
            except 双亲争收.收尸异常 as e:
                桶[键] = ("败", e)
            finally:
                c.close()

        t1 = threading.Thread(target=等待方, args=("甲", "9001"), name="等待方甲")
        t2 = threading.Thread(target=等待方, args=("乙", "9002"), name="等待方乙")
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        self.assertEqual(sorted(v[0] for v in 桶.values()), ["胜", "败"])
        胜方 = next(k for k, v in 桶.items() if v[0] == "胜")
        胜出父号 = 桶[胜方][1]["胜出进程号"]
        # 败方再起一次等待（再投）
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.再投闸(c, "733", "9002" if 胜出父号 == "9001" else "9001")
            self.assertEqual(ctx.exception.错码, 封印.错码_同票双胜)
        finally:
            c.close()
        核 = self._核("733")
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertEqual(核["胜出父号"], 胜出父号)

    # —— 封印缺位：无封印不得双胜，错码胜出收号封印空 ——

    def test_无封印再投_亮胜出收号封印空_维持胜出绿(self):
        self._备尸("734")
        self._争收("734", "9001")
        # 直接揭掉封印留痕，模拟胜出后封印缺位（缺口双胜口袋）
        c = 连接()
        try:
            封印.揭封印(c, "734")
        finally:
            c.close()
        self.assertIsNone(self._封印行("734"))
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.再投闸(c, "734", "9002")
            self.assertEqual(ctx.exception.错码, 封印.错码_封印空)
            self.assertIn("胜出收号封印空", str(ctx.exception))
        finally:
            c.close()
        # 无封印不得双胜并维持胜出绿
        核 = self._核("734")
        self.assertEqual(核["争收集合基数"], 1)
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertFalse(核["胜出徽"]["双亮"])

    # —— 双胜例路径：揭封印后再投 ——

    def test_双胜_揭封印后再投_双胜出不出徽不双亮(self):
        self._备尸("735")
        self._争收("735", "9001")
        c = 连接()
        try:
            揭 = 封印.揭封印(c, "735")
        finally:
            c.close()
        self.assertEqual(揭["状态"], "已揭")
        # 揭封印后再投：按拍中臂（原胜出那一条）收口，再投仍整拒
        for 方 in ("9001", "9002"):
            c = 连接()
            try:
                with self.assertRaises(封印.收尸异常) as ctx:
                    封印.再投闸(c, "735", 方)
                # 封印槽空 → 封印空错码；但双胜出不出
                self.assertEqual(ctx.exception.错码, 封印.错码_封印空)
            finally:
                c.close()
        核 = self._核("735")
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertEqual(核["胜出父号"], "9001")
        self.assertEqual(self._有效数("735"), 1)

    # —— 邻子封印贴甲：串号停 ——

    def test_邻子封印贴甲_甲胜出行停胜出后_邻子封印拒(self):
        self._备尸("736")
        self._备尸("737")
        胜甲 = self._争收("736", "9001")  # 甲胜出
        # 把甲的封印贴给乙的再投闸（邻子串号）
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.再投闸(c, "737", "9002", 贴封印号=胜甲["封印号"])
            self.assertEqual(ctx.exception.错码, 封印.错码_邻子封印)
        finally:
            c.close()
        # 乙仍待收，甲胜出行原样停在胜出后
        核乙 = self._核("737")
        self.assertEqual(核乙["态"], "僵尸")
        self.assertEqual(核乙["争收集合基数"], 0)
        self.assertFalse(核乙["胜出徽"]["亮"])
        核甲 = self._核("736")
        self.assertEqual(核甲["争收集合基数"], 1)
        self.assertEqual(核甲["封印"]["封印号"], 胜甲["封印号"])
        # 封印号禁邻子复用：甲封印号不等于乙任何行
        c = 连接()
        try:
            乙封 = c.execute(
                "SELECT COUNT(*) n FROM 胜出收号封印表 WHERE 子号='737'"
            ).fetchone()["n"]
        finally:
            c.close()
        self.assertEqual(乙封, 0)

    # —— 改胜出入口：手改胜出父号整拒 ——

    def test_改胜出_父号只读_有封印冻结无封印空(self):
        self._备尸("738")
        self._争收("738", "9001")
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.改胜出闸(c, "738", "9999")
            self.assertEqual(ctx.exception.错码, 封印.错码_宣称冻结)
        finally:
            c.close()
        c = 连接()
        try:
            封印.揭封印(c, "738")
        finally:
            c.close()
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.改胜出闸(c, "738", "9999")
            self.assertEqual(ctx.exception.错码, 封印.错码_封印空)
            self.assertIn("胜出收号封印空", str(ctx.exception))
        finally:
            c.close()
        # 胜出父号未被改动
        核 = self._核("738")
        self.assertEqual(核["胜出父号"], "9001")

    # —— 半截封印：掐断回胜出前水位，禁假胜出绿 ——

    def test_半截封印_拉起回胜出前_禁假胜出绿(self):
        self._备尸("739")
        c = 连接()
        try:
            with self.assertRaises(双亲争收.收尸异常):
                等待半截收割.半截争收(c, "739", "9001")
        finally:
            c.close()
        self.assertEqual(self._在封数(), 0)  # 封印随事务回滚
        核 = self._核("739")
        self.assertEqual(核["态"], "僵尸")
        self.assertEqual(核["队列状态"], "待收")
        self.assertEqual(核["争收集合基数"], 0)
        self.assertFalse(核["胜出徽"]["亮"])  # 禁假胜出绿
        self.assertFalse(核["封印有无"])
        self.assertEqual(self._有效数("739"), 0)
        # 再争可成功，成功后封印只钉一枚
        回 = self._争收("739", "9001")
        self.assertTrue(回["胜出"])
        self.assertEqual(self._在封数(), 1)
        self.assertEqual(self._核("739")["争收集合基数"], 1)

    # —— 平行双钉：库层唯一索引兜底 ——

    def test_平行双钉即破_单钉索引禁双开(self):
        import sqlite3

        self._备尸("740")
        self._争收("740", "9001")
        c = 连接()
        try:
            c.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(
                    "INSERT INTO 胜出收号封印表"
                    "(子号,胜出父号,收号,封印号,状态,封印时,时刻) "
                    "VALUES('740','9002','RP-x','胜封fake','在封','t','t')"
                )
            c.execute("ROLLBACK")
        finally:
            c.close()
        self.assertEqual(self._在封数(), 1)
        # 同票落封印再调也失败闭
        c = 连接()
        try:
            with self.assertRaises(封印.收尸异常) as ctx:
                封印.同票落封印(c, "740", "9002", "RP-y")
            self.assertEqual(ctx.exception.错码, 封印.错码_双钉)
        finally:
            c.close()

    # —— 封印号全局唯一：禁邻子复用，揭封后旧号不复用 ——

    def test_封印号禁邻子复用_揭封后新号不复用旧号(self):
        import sqlite3

        self._备尸("744")
        self._备尸("745")
        甲封 = self._争收("744", "9001")["封印号"]
        乙封 = self._争收("745", "9001")["封印号"]
        self.assertNotEqual(甲封, 乙封)  # 邻子不复用
        # 库层：把甲的封印号插到乙身上必炸全局唯一索引
        c = 连接()
        try:
            c.execute("BEGIN IMMEDIATE")
            with self.assertRaises(sqlite3.IntegrityError):
                c.execute(
                    "INSERT INTO 胜出收号封印表"
                    "(子号,胜出父号,收号,封印号,状态,封印时,时刻) "
                    "VALUES('745','9002','RP-z',?,'已揭','t','t')",
                    (甲封,),
                )
            c.execute("ROLLBACK")
        finally:
            c.close()
        # 揭封后同票再钉（模拟新一轮胜出）必须发新号，旧号留痕不复用
        c = 连接()
        try:
            封印.揭封印(c, "744")
        finally:
            c.close()
        c = 连接()
        try:
            新封 = 封印.同票落封印(c, "744", "9001", "RP-new")
        finally:
            c.close()
        self.assertNotEqual(新封["封印号"], 甲封)
        self.assertTrue(新封["封印号"].startswith("胜封"))

    # —— 收号摘要与退出账前六位对拍 ——

    def test_收号摘要_对拍退出账字节前六位(self):
        self._备尸("741")
        回 = self._争收("741", "9001")
        账 = self._退出账行("741")
        整行 = "|".join(str(账[k]) for k in ("账号", "进程号", "退出码", "退出时", "说明"))
        期望 = 整行.encode("utf-8")[:6].decode("utf-8", errors="ignore")
        self.assertEqual(回["收号摘要"], 期望)
        self.assertEqual(self._封印行("741")["收号摘要"], 期望)
        # 摘要长度恰为六字节
        self.assertEqual(len(期望.encode("utf-8")), 6)
        核 = self._核("741")
        self.assertEqual(核["收号摘要"], 期望)

    # —— 争收页胜出行与核证格对齐 ——

    def test_胜出行与核证格对齐_页角同数(self):
        self._备尸("742")
        self._争收("742", "9001")
        核 = self._核("742")
        c = 连接()
        try:
            口 = 封印.争收集合(c, "742")
            基数 = 封印.争收集合基数(c, "742")
        finally:
            c.close()
        self.assertEqual(基数, 1)
        self.assertEqual(len(口), 核["争收集合基数"])
        self.assertEqual(口[0]["收割方"], 核["胜出父号"])
        self.assertEqual(口[0]["收号"], 核["胜出摘要"]["收号"])
        self.assertTrue(核["核对位"]["胜出集合钉一"])
        self.assertTrue(核["核对位"]["封印与胜出同票"])
        self.assertTrue(核["核对位"]["胜出徽不双亮"])

    # —— 现场/巡检包夹具口径 ——

    def test_查现场_错码分家_夹具后缀分册(self):
        self._备尸("743")
        self._争收("743", "9001")
        c = 连接()
        try:
            现场 = 封印.查现场(c)
        finally:
            c.close()
        self.assertTrue(现场["接写"])
        self.assertEqual(现场["在封数"], 1)
        self.assertTrue(现场["胜出集合钉一"])
        for 码 in 现场["错码分家"]:
            self.assertTrue(码.startswith("28-"))  # 禁与管关闭世代题共用错码
        册目录 = 预置目录 / "争收"
        单胜 = json.loads((册目录 / "胜出封印单胜册.json").read_text(encoding="utf-8"))
        双胜 = json.loads((册目录 / "胜出封印双胜册.json").read_text(encoding="utf-8"))
        self.assertEqual(单胜["夹具后缀"], "单胜")
        self.assertEqual(双胜["夹具后缀"], "双胜")
        self.assertTrue(单胜["错码字段分家"])
        self.assertTrue(双胜["错码字段分家"])
        for 册 in (单胜, 双胜):
            for 码 in 册["错码分家"]:
                self.assertTrue(码.startswith("28-"))


class 租约戳臂封印测试(封印基座):
    臂 = 双亲争收.租约戳臂


class 收号行臂封印测试(封印基座):
    臂 = 双亲争收.收号行臂


if __name__ == "__main__":
    unittest.main()
