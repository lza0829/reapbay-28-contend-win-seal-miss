import React, { useEffect, useState } from "react";
import { 取, 递 } from "../api.js";
import Table from "../Table.jsx";

const 落败文案 = "争收落败";
const 封印空错码 = "28-胜出收号封印空";

function 解析错(e) {
  const 文 = String(e.message || e);
  try {
    const j = JSON.parse(文);
    // 后端失败闭体：{"detail": {"错码": ..., "文": ...}} 或纯文本 detail
    if (j && typeof j.detail === "object" && j.detail) {
      return { 错码: j.detail.错码 || "", 文: j.detail.文 || 文 };
    }
    if (j && j.错码) return { 错码: j.错码, 文: j.文 || 文 };
    return { 错码: "", 文 };
  } catch {
    return { 错码: "", 文 };
  }
}

export default function 争收页() {
  const [臂, set臂] = useState("");
  const [pid, setPid] = useState("730");
  const [甲, set甲] = useState("9001");
  const [乙, set乙] = useState("9002");
  const [改父号, set改父号] = useState("9999");
  const [核, set核] = useState(null);
  const [集合口, set集合口] = useState(null);
  const [挂账, set挂账] = useState(null);
  const [租约, set租约] = useState([]);
  const [日志, set日志] = useState([]);
  const [err, setErr] = useState("");
  const [错码, set错码] = useState("");
  const [忙, set忙] = useState(false);

  const 记 = (线) => set日志((l) => [{ 时: new Date().toLocaleTimeString(), ...线 }, ...l].slice(0, 12));

  const 刷 = async () => {
    set臂((await 取("/争收/臂"))["臂"]);
    set挂账(await 取("/争收/挂账"));
    set租约(await 取("/争收租约"));
    if (pid) {
      try {
        const k = await 取(`/争收/核证?僵尸进程号=${encodeURIComponent(pid)}`);
        set核(k);
        set集合口(await 取(`/争收/争收集合?僵尸进程号=${encodeURIComponent(pid)}`));
      } catch {
        set核(null);
        set集合口(null);
      }
    }
  };

  useEffect(() => {
    刷().catch((e) => setErr(String(e.message || e)));
  }, []);

  const 包 = async (名, fn) => {
    setErr("");
    set错码("");
    set忙(true);
    try {
      const r = await fn();
      记({ 线: 名, 果: "通", 文: JSON.stringify(r) });
      await 刷();
      return r;
    } catch (e) {
      const { 错码: 码, 文 } = 解析错(e);
      setErr(文);
      set错码(码);
      记({ 线: 名, 果: "拒", 文: 码 ? `${码} · ${文}` : 文 });
      await 刷().catch(() => {});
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
  // 题28：败方再投入口与改胜出入口拆开跑
  const 再投 = () => 包("败方再投（同票整拒双胜）", () => 递("/争收/再投", { 僵尸进程号: pid, 再投方: 乙 }));
  const 改胜出 = () =>
    包("改胜出（父号只读·整拒）", () => 递("/争收/改胜出", { 僵尸进程号: pid, 手改胜出父号: 改父号 }));
  const 揭封印 = () => 包("揭封印（双胜例路径）", () => 递("/争收/揭封印", { 僵尸进程号: pid }));

  const 胜出进程号 = 核?.胜出摘要?.胜出进程号;
  const 有效收号数 = 核?.有效收号数;
  const 集合基数 = 核?.争收集合基数;
  // 页角与争收集合接口同源同数
  const 页角基数 = 集合口?.争收集合基数;
  const 同源 = 集合口 ? 页角基数 === 集合基数 : true;

  return (
    <div>
      <h1 className="题">争收页 · 双亲争收</h1>
      <p className="述">
        双等待同咬一僵尸：同票占用唯一胜出证据并清态，败方失败闭空手，回包固定「{落败文案}」。
        胜出成功同票落「胜封」封印，只许一钉；胜出后败方再投同票整拒双胜，无封印亮「胜出收号封印空」并维持胜出绿。
      </p>
      {err && (
        <pre className="码">
          {错码 && <span className="徽章 拒" style={{ marginRight: 8 }}>{错码}</span>}
          {err}
        </pre>
      )}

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
        <label className="字段">
          手改胜出父号（只读演示）
          <input value={改父号} onChange={(e) => set改父号(e.target.value)} />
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
      <div className="行">
        <button className="主钮" onClick={再投} disabled={忙}>败方再投（再投闸·拆开跑）</button>
        <button className="次" onClick={改胜出} disabled={忙}>改胜出（改胜闸·拆开跑）</button>
        <button className="次" onClick={揭封印} disabled={忙}>揭封印（双胜例）</button>
      </div>

      <h2 className="节题">胜出徽章（与有效收号同源，胜出徽不双亮）</h2>
      <div className="徽章行">
        {胜出进程号 ? (
          <span className="徽章 胜">
            <span className="徽章键">胜出父号（只读）</span>
            <span className="徽章值">{胜出进程号}</span>
          </span>
        ) : (
          <span className="徽章 无">
            <span className="徽章键">胜出父号</span>
            <span className="徽章值">暂无胜出（待收）</span>
          </span>
        )}
        <span className={有效收号数 === 1 ? "徽章 通" : 有效收号数 > 1 ? "徽章 拒" : "徽章 无"}>
          <span className="徽章键">有效收号数</span>
          <span className="徽章值">{有效收号数 ?? "—"}（恒≤1）</span>
        </span>
        <span className={核?.胜出徽?.双亮 ? "徽章 拒" : 核?.胜出徽?.亮 ? "徽章 通" : "徽章 无"}>
          <span className="徽章键">胜出徽</span>
          <span className="徽章值">{核 ? `${核.胜出徽.盏数} 盏${核.胜出徽.双亮 ? "（双亮·破）" : ""}` : "—"}</span>
        </span>
        <span className={核?.封印有无 ? "徽章 通" : "徽章 无"}>
          <span className="徽章键">封印有无</span>
          <span className="徽章值">{核?.封印有无 ? `在封 · ${核.封印.封印号}` : "无封印"}</span>
        </span>
        <span className="徽章 无">
          <span className="徽章键">当前臂</span>
          <span className="徽章值">{臂}</span>
        </span>
      </div>

      <h2 className="节题">按僵尸号核证（胜出行与核证格对齐）</h2>
      {核 ? (
        <>
          <Table
            columns={[
              { key: "项", title: "项" },
              { key: "值", title: "值" },
            ]}
            rows={[
              { 项: "子号", 值: 核.子号 },
              { 项: "态", 值: 核.态 },
              { 项: "臂", 值: 核.臂 },
              { 项: "胜出父号（只读）", 值: 核.胜出父号 ?? "—" },
              { 项: "有效收号数", 值: 核.有效收号数 },
              { 项: "争收集合基数（钉一）", 值: 核.争收集合基数 },
              { 项: "收号摘要（退出账前六位）", 值: 核.收号摘要 ?? "—" },
              { 项: "封印有无", 值: String(核.封印有无) },
              { 项: "封印号", 值: 核.封印?.封印号 ?? "—" },
              { 项: "封印时", 值: 核.封印?.封印时 ?? "—" },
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
          {/* 胜出收号封印空与核对格同屏 */}
          {错码 === 封印空错码 && (
            <p className="徽章 拒" style={{ display: "inline-block", marginTop: 8 }}>
              胜出收号封印空：无封印不得双胜，胜出绿维持（争收集合基数={核.争收集合基数}）
            </p>
          )}
        </>
      ) : (
        <p className="述">该僵尸号不在树，先备尸。</p>
      )}

      <h2 className="节题">争收集合（接口语义名「争收集合」，页角与接口同源）</h2>
      <div className="徽章行">
        <span className={同源 ? "徽章 通" : "徽章 拒"}>
          <span className="徽章键">页角基数</span>
          <span className="徽章值">{页角基数 ?? "—"}</span>
        </span>
        <span className={同源 ? "徽章 通" : "徽章 拒"}>
          <span className="徽章键">核证基数</span>
          <span className="徽章值">{集合基数 ?? "—"}</span>
        </span>
        <span className="徽章 无">
          <span className="徽章键">同源</span>
          <span className="徽章值">{String(同源)}</span>
        </span>
      </div>
      <Table
        columns={[
          { key: "收号", title: "收号" },
          { key: "僵尸进程号", title: "子号" },
          { key: "收割方", title: "胜出父号" },
          { key: "收割时", title: "收割时" },
          { key: "有效", title: "有效" },
        ]}
        rows={集合口?.争收集合 ?? []}
        empty="争收集合为空（待收或未胜出）"
      />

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
