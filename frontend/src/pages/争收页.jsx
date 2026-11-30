import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 落败文案 = "争收落败";

export default function 争收页() {
  const [臂, set臂] = useState("");
  const [pid, setPid] = useState("710");
  const [甲, set甲] = useState("9001");
  const [乙, set乙] = useState("9002");
  const [核, set核] = useState(null);
  const [挂账, set挂账] = useState(null);
  const [租约, set租约] = useState([]);
  const [日志, set日志] = useState([]);
  const [err, setErr] = useState("");
  const [忙, set忙] = useState(false);

  const 记 = (线) => set日志((l) => [{ 时: new Date().toLocaleTimeString(), ...线 }, ...l].slice(0, 12));

  const 刷 = async () => {
    set臂((await 取("/争收/臂"))["臂"]);
    set挂账(await 取("/争收/挂账"));
    set租约(await 取("/争收租约"));
    if (pid) {
      try {
        set核(await 取(`/争收/核证?僵尸进程号=${encodeURIComponent(pid)}`));
      } catch {
        set核(null);
      }
    }
  };

  useEffect(() => {
    刷().catch((e) => setErr(String(e.message || e)));
  }, []);

  const 包 = async (名, fn) => {
    setErr("");
    set忙(true);
    try {
      const r = await fn();
      记({ 线: 名, 果: "通", 文: JSON.stringify(r) });
      await 刷();
      return r;
    } catch (e) {
      const 文 = String(e.message || e);
      setErr(文);
      记({ 线: 名, 果: "拒", 文 });
    } finally {
      set忙(false);
    }
  };

  const 对撞 = () =>
    包("真双线程对撞", () =>
      递("/争收/对撞", { 僵尸进程号: pid, 等待方甲: 甲, 等待方乙: 乙 })
    );

  const 单口 = () => 包("单口收割（正例对照）", () => 递("/争收", { 僵尸进程号: pid, 收割方: 甲 }));
  const 备尸 = () => 包("备尸", () => 递("/争收/备尸", { 僵尸进程号: pid }));
  const 抹证 = () => 包("抹证（负例）", () => 递("/争收/抹证", { 僵尸进程号: pid }));
  const 半截 = () => 包("半截收割（回滚）", () => 递("/争收/半截", { 僵尸进程号: pid, 收割方: 甲 }));
  const 切臂 = () =>
    包("切换争收臂", () =>
      递("/争收/臂", { 臂: 臂 === "争收租约戳臂" ? "胜出收号行臂" : "争收租约戳臂" })
    );

  const 胜出进程号 = 核?.胜出摘要?.胜出进程号;
  const 有效收号数 = 核?.有效收号数;

  return (
    <div>
      <h1 className="题">争收页 · 双亲争收</h1>
      <p className="述">
        双等待同咬一僵尸：同票占用唯一胜出证据并清态，败方失败闭空手，回包固定「{落败文案}」。
        前端互斥按钮不算锁——对撞由服务端真双线程各持独立连接抢 BEGIN IMMEDIATE。
      </p>
      {err && <pre className="码">{err}</pre>}

      <div className="行">
        <label className="字段">
          僵尸号
          <input value={pid} onChange={(e) => setPid(e.target.value)} />
        </label>
        <label className="字段">
          等待方甲
          <input value={甲} onChange={(e) => set甲(e.target.value)} />
        </label>
        <label className="字段">
          等待方乙
          <input value={乙} onChange={(e) => set乙(e.target.value)} />
        </label>
      </div>
      <div className="行">
        <button className="次" onClick={备尸} disabled={忙}>备尸（落待收僵尸）</button>
        <button className="主钮" onClick={对撞} disabled={忙}>真双线程对撞</button>
        <button className="次" onClick={单口} disabled={忙}>单口收割（正例）</button>
        <button className="次" onClick={抹证} disabled={忙}>抹证（负例）</button>
        <button className="次" onClick={半截} disabled={忙}>半截收割（回滚）</button>
        <button className="次" onClick={切臂} disabled={忙}>切到{臂 === "争收租约戳臂" ? "收号行臂" : "租约戳臂"}</button>
        <button className="次" onClick={刷}>刷新核证</button>
      </div>

      <h2 className="节题">胜出徽章（与有效收号同源）</h2>
      <div className="徽章行">
        {胜出进程号 ? (
          <span className="徽章 胜">
            <span className="徽章键">胜出进程号</span>
            <span className="徽章值">{胜出进程号}</span>
          </span>
        ) : (
          <span className="徽章 无">
            <span className="徽章键">胜出进程号</span>
            <span className="徽章值">暂无胜出（待收）</span>
          </span>
        )}
        <span className={有效收号数 === 1 ? "徽章 通" : 有效收号数 > 1 ? "徽章 拒" : "徽章 无"}>
          <span className="徽章键">有效收号数</span>
          <span className="徽章值">{有效收号数 ?? "—"}（恒≤1）</span>
        </span>
        <span className="徽章 无">
          <span className="徽章键">当前臂</span>
          <span className="徽章值">{臂}</span>
        </span>
      </div>

      <h2 className="节题">按僵尸号核证</h2>
      {核 ? (
        <>
          <Table
            columns={[
              { key: "项", title: "项" },
              { key: "值", title: "值" },
            ]}
            rows={[
              { 项: "态", 值: 核.态 },
              { 项: "臂", 值: 核.臂 },
              { 项: "有效收号数", 值: 核.有效收号数 },
              { 项: "队列状态", 值: 核.队列状态 || "—" },
              {
                项: "证据有无",
                值: `争收租约戳=${核.证据有无.争收租约戳} / 有效收号行=${核.证据有无.有效收号行}`,
              },
              {
                项: "胜出摘要",
                值: 核.胜出摘要 ? `${核.胜出摘要.胜出进程号} · ${核.胜出摘要.收号}` : "无（空手）",
              },
              { 项: "valid", 值: String(核.valid) },
            ]}
          />
          <Table
            columns={[
              { key: "位", title: "核对位" },
              {
                key: "值",
                title: "值",
                className: (r) => (r.值 === "1" ? "通" : "拒"),
              },
            ]}
            rows={Object.entries(核.核对位).map(([位, v]) => ({ 位, 值: String(v) }))}
          />
        </>
      ) : (
        <p className="述">该僵尸号不在树，先备尸。</p>
      )}

      <h2 className="节题">挂账总核（有效收号接口长度恒一）</h2>
      {挂账 && (
        <Table
          columns={[
            { key: "项", title: "项" },
            { key: "值", title: "值" },
          ]}
          rows={[
            { 项: "有效收号总数", 值: 挂账.有效收号总数 },
            { 项: "挂账僵尸数", 值: 挂账.挂账僵尸数 },
            { 项: "每僵尸有效收号恒一", 值: String(挂账.每僵尸有效收号恒一) },
            { 项: "双写嫌疑", 值: JSON.stringify(挂账.双写嫌疑) },
          ]}
        />
      )}

      <h2 className="节题">争收租约戳册（一僵尸一戳）</h2>
      <Table
        columns={[
          { key: "僵尸进程号", title: "僵尸进程号" },
          { key: "租约戳", title: "租约戳" },
          { key: "胜出进程号", title: "胜出进程号" },
          { key: "占用时", title: "占用时" },
        ]}
        rows={租约}
        empty="无租约（收号行臂或尚未争收）"
      />

      <h2 className="节题">操作日志（胜败形态可区分）</h2>
      <Table
        columns={[
          { key: "时", title: "时" },
          { key: "线", title: "线" },
          {
            key: "果",
            title: "果",
            className: (r) => (r.果 === "通" ? "通" : "拒"),
          },
          { key: "文", title: "回包/错文" },
        ]}
        rows={日志}
        empty="尚未操作"
      />
    </div>
  );
}
