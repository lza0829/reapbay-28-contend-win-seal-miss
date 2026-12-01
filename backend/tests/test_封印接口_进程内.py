"""进程内 HTTP 端到端测试（FastAPI TestClient 驱动真实路由栈）。

沙箱内 uvicorn 端口跨进程不可达，test_争收接口.py 会 skip；
本测试在同进程内跑完整 ASGI 路由（含真双线程对撞、409 错码 JSON 体），
口径与 test_争收接口.py 完全一致，并补题28封印的 08-12 组用例。
"""

import os
import tempfile
import unittest

os.environ.setdefault("数据目录", tempfile.mkdtemp(prefix="reapbay-http-"))

from fastapi.testclient import TestClient

from app.main import app
from app.modules import 双亲争收


class 争收HTTP测试(unittest.TestCase):
    def setUp(self):
        self.c = TestClient(app)
        self.c.__enter__()
        self.c.post("/演示/复位")
        双亲争收.设臂(双亲争收.租约戳臂)

    def tearDown(self):
        self.c.__exit__(None, None, None)

    def test_00_健康与臂(self):
        self.assertEqual(self.c.get("/健康").json()["ok"], True)
        r = self.c.get("/争收/臂")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["臂"], "争收租约戳臂")

    def test_01_对撞_单胜出败方空手中文落败(self):
        self.assertEqual(self.c.post("/争收/备尸", json={"僵尸进程号": "711"}).status_code, 200)
        r = self.c.post(
            "/争收/对撞",
            json={"僵尸进程号": "711", "等待方甲": "9001", "等待方乙": "9002"},
        )
        self.assertEqual(r.status_code, 200)
        b = r.json()
        self.assertEqual(b["胜出场数"], 1)
        self.assertTrue(b["败方空手"])
        self.assertEqual(b["核证"]["有效收号数"], 1)
        self.assertEqual(len(b["收尸账行"]), 1)

    def test_03_抹证后再双等_整拒无第二号(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "712"})
        self.c.post("/争收", json={"僵尸进程号": "712", "收割方": "9001"})
        self.assertEqual(self.c.post("/争收/抹证", json={"僵尸进程号": "712"}).status_code, 200)
        for 方 in ("9001", "9002"):
            r = self.c.post("/争收", json={"僵尸进程号": "712", "收割方": 方})
            self.assertEqual(r.status_code, 409)
            self.assertIn("争收落败", r.text)

    def test_04_半截拉起仍待收(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "714"})
        r = self.c.post("/争收/半截", json={"僵尸进程号": "714", "收割方": "9001"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("故障注入", r.json()["半截失败"])
        self.assertEqual(r.json()["拉起后核证"]["态"], "僵尸")

    def test_08_单胜_胜出同票落封印_集合钉一(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "730"})
        r = self.c.post("/争收", json={"僵尸进程号": "730", "收割方": "9001"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.json()["封印号"].startswith("胜封"))
        核 = self.c.get("/争收/核证", params={"僵尸进程号": "730"}).json()
        self.assertTrue(核["封印有无"])
        self.assertEqual(核["争收集合基数"], 1)
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertFalse(核["胜出徽"]["双亮"])
        口 = self.c.get("/争收/争收集合", params={"僵尸进程号": "730"}).json()
        self.assertEqual(口["争收集合基数"], 核["争收集合基数"])  # 页角同数
        self.assertTrue(口["胜出集合钉一"])
        现场 = self.c.get("/核证/胜出封印").json()
        self.assertTrue(现场["胜出集合钉一"])
        self.assertTrue(all(码.startswith("28-") for 码 in 现场["错码分家"]))

    def test_09_败方再投_整拒双胜_入口拆开(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "731"})
        self.c.post("/争收", json={"僵尸进程号": "731", "收割方": "9001"})
        r = self.c.post("/争收/再投", json={"僵尸进程号": "731", "再投方": "9002"})
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"]["错码"], "28-同票整拒双胜")  # 错码字段分家
        核 = self.c.get("/争收/核证", params={"僵尸进程号": "731"}).json()
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])
        r2 = self.c.post(
            "/争收/改胜出", json={"僵尸进程号": "731", "手改胜出父号": "9999"}
        )
        self.assertEqual(r2.status_code, 409)
        self.assertEqual(r2.json()["detail"]["错码"], "28-胜出宣称冻结")

    def test_10_揭封印双胜例_再投亮封印空_不出双胜出(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "735"})
        self.c.post("/争收", json={"僵尸进程号": "735", "收割方": "9001"})
        r = self.c.post("/争收/揭封印", json={"僵尸进程号": "735"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["状态"], "已揭")
        r2 = self.c.post("/争收/再投", json={"僵尸进程号": "735", "再投方": "9002"})
        self.assertEqual(r2.status_code, 409)
        self.assertEqual(r2.json()["detail"]["错码"], "28-胜出收号封印空")
        核 = self.c.get("/争收/核证", params={"僵尸进程号": "735"}).json()
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertTrue(核["胜出徽"]["亮"])  # 维持胜出绿
        self.assertEqual(核["胜出父号"], "9001")

    def test_11_邻子封印贴来_串号停(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "736"})
        self.c.post("/争收/备尸", json={"僵尸进程号": "737"})
        胜 = self.c.post("/争收", json={"僵尸进程号": "736", "收割方": "9001"}).json()
        r = self.c.post(
            "/争收/再投",
            json={"僵尸进程号": "737", "再投方": "9002", "封印号": 胜["封印号"]},
        )
        self.assertEqual(r.status_code, 409)
        self.assertEqual(r.json()["detail"]["错码"], "28-邻子封印拒")
        核 = self.c.get("/争收/核证", params={"僵尸进程号": "737"}).json()
        self.assertEqual(核["态"], "僵尸")
        self.assertEqual(核["争收集合基数"], 0)

    def test_12_半截封印_禁假胜出绿(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "739"})
        r = self.c.post("/争收/半截", json={"僵尸进程号": "739", "收割方": "9001"})
        self.assertEqual(r.status_code, 200)
        核 = r.json()["拉起后核证"]
        self.assertEqual(核["态"], "僵尸")
        self.assertFalse(核["封印有无"])
        self.assertEqual(核["争收集合基数"], 0)
        self.assertFalse(核["胜出徽"]["亮"])

    def test_13_收尸验_封印核对位全绿(self):
        self.c.post("/争收/备尸", json={"僵尸进程号": "742"})
        self.c.post("/争收", json={"僵尸进程号": "742", "收割方": "9001"})
        v = self.c.get("/收尸验").json()
        self.assertTrue(v["valid"])
        self.assertTrue(v["核对位"]["封印与胜出同票"])
        self.assertEqual(v["已收无封印"], [])
        self.assertEqual(v["孤封印"], [])


if __name__ == "__main__":
    unittest.main()
