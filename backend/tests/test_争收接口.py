"""端到端 HTTP 测试：对运行中的 uvicorn 打 /争收/* 接口。

本测试不自起子进程（沙箱内 Popen 服务端口不可达），服务地址取环境变量
REAPBAY_BASE（如 http://127.0.0.1:12400）；未提供则 skip。
CI/本地可先 `uvicorn app.main:app --port 12400` 再设变量跑本测试。

重点核：
- /争收/对撞 是服务端真双线程对撞（前端连点两次冒充双线程一律不算）；
- 败方 HTTP 回包含固定中文「争收落败」且空手；
- 有效收号接口长度恒一；争收页胜出徽章与有效收号同源。
"""

import json
import os
import unittest
import urllib.error
import urllib.parse
import urllib.request

基址 = os.environ.get("REAPBAY_BASE", "").rstrip("/")


def _请(method: str, path: str, body=None):
    安全路径 = urllib.parse.quote(path, safe="/?=&")  
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"{基址}{安全路径}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


@unittest.skipUnless(基址, "未设 REAPBAY_BASE，跳过 HTTP 端到端测试")
class 争收接口测试(unittest.TestCase):
    def test_00_复位与臂(self):
        码, r = _请("POST", "/演示/复位")
        self.assertEqual(码, 200)
        码, r = _请("GET", "/争收/臂")
        self.assertEqual(码, 200)
        self.assertEqual(r["臂"], "争收租约戳臂")  

    def test_01_对撞_单胜出败方空手中文落败(self):
        码, _ = _请("POST", "/争收/备尸", {"僵尸进程号": "711", "名": "对撞尸"})
        self.assertEqual(码, 200)
        码, r = _请(
            "POST",
            "/争收/对撞",
            {"僵尸进程号": "711", "等待方甲": "9001", "等待方乙": "9002"},
        )
        self.assertEqual(码, 200)
        self.assertEqual(r["胜出场数"], 1)
        self.assertTrue(r["败方空手"])
        self.assertIn(r["胜出方"], ("甲", "乙"))
        self.assertEqual(
            r["胜出进程号"], "9001" if r["胜出方"] == "甲" else "9002"
        )
        败者 = r["乙"] if r["胜出方"] == "甲" else r["甲"]
        self.assertFalse(败者["胜出"])
        self.assertIn("争收落败", 败者["错"])  
        self.assertEqual(r["核证"]["有效收号数"], 1)
        self.assertEqual(len(r["收尸账行"]), 1)  

    def test_02_核证接口长度恒一_徽章同源(self):
        码, r = _请("GET", "/争收/核证?僵尸进程号=711")
        self.assertEqual(码, 200)
        self.assertEqual(r["有效收号数"], 1)
        self.assertIsNotNone(r["胜出摘要"])
        
        self.assertTrue(r["证据有无"]["有效收号行"])
        码, 挂 = _请("GET", "/争收/挂账")
        self.assertEqual(码, 200)
        self.assertTrue(挂["每僵尸有效收号恒一"])
        self.assertEqual(挂["双写嫌疑"], [])

    def test_03_抹证后再双等_整拒无第二号(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "712"})
        _请("POST", "/争收", {"僵尸进程号": "712", "收割方": "9001"})
        码, r = _请("POST", "/争收/抹证", {"僵尸进程号": "712"})
        self.assertEqual(码, 200)
        for 方 in ("9001", "9002"):
            码, 文 = _请("POST", "/争收", {"僵尸进程号": "712", "收割方": 方})
            self.assertEqual(码, 409)
            self.assertIn("争收落败", 文)
        码, 核 = _请("GET", "/争收/核证?僵尸进程号=712")
        self.assertEqual(码, 200)
        self.assertEqual(核["有效收号数"], 1)  
        self.assertNotEqual(核["有效收号数"], 2)

    def test_04_半截拉起仍待收(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "714"})
        码, r = _请(
            "POST", "/争收/半截", {"僵尸进程号": "714", "收割方": "9001"}
        )
        self.assertEqual(码, 200)
        self.assertIn("故障注入", r["半截失败"])
        self.assertEqual(r["拉起后核证"]["态"], "僵尸")
        self.assertEqual(r["拉起后核证"]["队列状态"], "待收")
        self.assertEqual(r["有效收号数"], 0)

    def test_05_邻证贴来仍待收(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "713"})
        _, 胜 = _请("GET", "/争收/核证?僵尸进程号=711")
        戳 = 胜["胜出摘要"]["租约戳"]
        码, 文 = _请(
            "POST",
            "/争收",
            {"僵尸进程号": "713", "收割方": "9002", "租约戳": 戳},
        )
        self.assertEqual(码, 409)
        self.assertIn("争收落败", 文)
        _, 核 = _请("GET", "/争收/核证?僵尸进程号=713")
        self.assertEqual(核["态"], "僵尸")
        self.assertEqual(核["有效收号数"], 0)

    def test_06_收尸验总核与切臂(self):
        码, r = _请("GET", "/收尸验")
        self.assertEqual(码, 200)
        self.assertTrue(r["valid"])
        self.assertTrue(all(r["核对位"].values()))
        码, r = _请("POST", "/争收/臂", {"臂": "胜出收号行臂"})
        self.assertEqual(码, 200)
        self.assertEqual(r["臂"], "胜出收号行臂")
        码, _ = _请("POST", "/争收/臂", {"臂": "争收租约戳臂"})
        self.assertEqual(码, 200)

    def test_07_旧收割入口_二次收割409不冒泡500(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "717"})
        码, r = _请("POST", "/收尸账/收割", {"僵尸进程号": "717"})
        self.assertEqual(码, 200)
        self.assertTrue(r["胜出"])

        码, 文 = _请("POST", "/收尸账/收割", {"僵尸进程号": "717"})
        self.assertEqual(码, 409)
        self.assertIn("争收落败", 文)

    # —— 题28：胜出收号封印 ——

    def test_08_单胜_胜出同票落封印_集合钉一(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "730"})
        码, r = _请("POST", "/争收", {"僵尸进程号": "730", "收割方": "9001"})
        self.assertEqual(码, 200)
        self.assertTrue(r["封印有无"])
        self.assertTrue(r["封印号"].startswith("胜封"))
        码, 核 = _请("GET", "/争收/核证?僵尸进程号=730")
        self.assertEqual(码, 200)
        self.assertTrue(核["封印有无"])
        self.assertEqual(核["争收集合基数"], 1)
        self.assertTrue(核["胜出徽"]["亮"])
        self.assertFalse(核["胜出徽"]["双亮"])
        self.assertEqual(核["收号摘要"], r["收号摘要"])
        码, 口 = _请("GET", "/争收/争收集合?僵尸进程号=730")
        self.assertEqual(码, 200)
        self.assertEqual(口["争收集合基数"], 核["争收集合基数"])  # 页角同数
        self.assertTrue(口["胜出集合钉一"])
        码, 现场 = _请("GET", "/核证/胜出封印")
        self.assertEqual(码, 200)
        self.assertTrue(现场["胜出集合钉一"])
        for 错 in 现场["错码分家"]:
            self.assertTrue(错.startswith("28-"))  # 错码字段分家

    def test_09_败方再投_整拒双胜_入口拆开(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "731"})
        _请("POST", "/争收", {"僵尸进程号": "731", "收割方": "9001"})
        码, 文 = _请("POST", "/争收/再投", {"僵尸进程号": "731", "再投方": "9002"})
        self.assertEqual(码, 409)
        self.assertIn("28-同票整拒双胜", 文)
        码, 核 = _请("GET", "/争收/核证?僵尸进程号=731")
        self.assertEqual(核["争收集合基数"], 1)  # 不可跳二
        self.assertFalse(核["胜出徽"]["双亮"])
        # 改胜出入口独立：父号只读，整拒且亮宣称冻结
        码, 文 = _请(
            "POST",
            "/争收/改胜出",
            {"僵尸进程号": "731", "手改胜出父号": "9999"},
        )
        self.assertEqual(码, 409)
        self.assertIn("28-胜出宣称冻结", 文)

    def test_10_揭封印双胜例_再投亮封印空_不出双胜出(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "735"})
        _请("POST", "/争收", {"僵尸进程号": "735", "收割方": "9001"})
        码, r = _请("POST", "/争收/揭封印", {"僵尸进程号": "735"})
        self.assertEqual(码, 200)
        self.assertEqual(r["状态"], "已揭")
        码, 文 = _请("POST", "/争收/再投", {"僵尸进程号": "735", "再投方": "9002"})
        self.assertEqual(码, 409)
        self.assertIn("28-胜出收号封印空", 文)  # 错码胜出收号封印空
        码, 核 = _请("GET", "/争收/核证?僵尸进程号=735")
        self.assertEqual(核["争收集合基数"], 1)
        self.assertFalse(核["胜出徽"]["双亮"])  # 双胜出不出、徽不双亮
        self.assertEqual(核["胜出父号"], "9001")
        # 无封印再投维持胜出绿
        self.assertTrue(核["胜出徽"]["亮"])

    def test_11_邻子封印贴来_串号停(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "736"})
        _请("POST", "/争收/备尸", {"僵尸进程号": "737"})
        _, 胜 = _请("POST", "/争收", {"僵尸进程号": "736", "收割方": "9001"})
        码, 文 = _请(
            "POST",
            "/争收/再投",
            {"僵尸进程号": "737", "再投方": "9002", "封印号": 胜["封印号"]},
        )
        self.assertEqual(码, 409)
        self.assertIn("28-邻子封印拒", 文)
        _, 核 = _请("GET", "/争收/核证?僵尸进程号=737")
        self.assertEqual(核["态"], "僵尸")
        self.assertEqual(核["争收集合基数"], 0)

    def test_12_半截封印_禁假胜出绿(self):
        _请("POST", "/争收/备尸", {"僵尸进程号": "739"})
        码, r = _请(
            "POST", "/争收/半截", {"僵尸进程号": "739", "收割方": "9001"}
        )
        self.assertEqual(码, 200)
        self.assertIn("故障注入", r["半截失败"])
        self.assertEqual(r["拉起后核证"]["态"], "僵尸")
        self.assertFalse(r["拉起后核证"]["封印有无"])
        self.assertEqual(r["拉起后核证"]["争收集合基数"], 0)
        self.assertFalse(r["拉起后核证"]["胜出徽"]["亮"])


if __name__ == "__main__":
    unittest.main()
