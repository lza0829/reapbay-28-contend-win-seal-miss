import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 页胜出封印() {
  const [现场, set现场] = useState(null);
  const [子号, set子号] = useState("730");
  const [核, set核] = useState(null);
  const [err, setErr] = useState("");

  const 刷 = async () => {
    setErr("");
    const x = await 取("/核证/胜出封印");
    set现场(x);
    if (子号) {
      try {
        set核(await 取(`/争收/核证?僵尸进程号=${encodeURIComponent(子号)}`));
      } catch (e) {
        set核(null);
        setErr(String(e.message || e));
      }
    }
  };

  useEffect(() => {
    刷().catch((e) => setErr(String(e.message || e)));
  }, []);

  return (
    <div>
      <h1 className="题">胜出封印核证 · 胜出收号封印</h1>
      <p className="述">
        胜出成功同票落封印（前缀「胜封」），同一子号只许一钉，部分唯一索引库层兜底；
        收口臂拍死「同票整拒双胜」：败方再投无封印亮「胜出收号封印空」且维持胜出绿，
        双胜只可能是缺口、不得成真。错码与管关闭世代题分家（统一 28 前缀）。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <label className="字段">
          子号
          <input value={子号} onChange={(e) => set子号(e.target.value)} />
        </label>
        <button className="次" onClick={刷}>刷新</button>
      </div>

      <h2 className="节题">页角总核（胜出集合钉一）</h2>
      {现场 && (
        <div className="徽章行">
          <span className={现场.胜出集合钉一 ? "徽章 通" : "徽章 拒"}>
            <span className="徽章键">胜出集合钉一</span>
            <span className="徽章值">{String(现场.胜出集合钉一)}</span>
          </span>
          <span className="徽章 无">
            <span className="徽章键">在封数</span>
            <span className="徽章值">{现场.在封数}</span>
          </span>
          <span className="徽章 无">
            <span className="徽章键">收口臂</span>
            <span className="徽章值">同票整拒双胜</span>
          </span>
        </div>
      )}

      <h2 className="节题">封印落表（只许一钉，禁双开）</h2>
      <Table
        columns={[
          { key: "编号", title: "编号" },
          { key: "子号", title: "子号" },
          { key: "胜出父号", title: "胜出父号（只读）" },
          { key: "收号", title: "收号" },
          { key: "收号摘要", title: "收号摘要（退出账前六位）" },
          { key: "封印号", title: "封印号（胜封）" },
          {
            key: "状态",
            title: "状态",
            className: (r) => (r.状态 === "在封" ? "通" : "拒"),
          },
          { key: "封印时", title: "封印时" },
        ]}
        rows={现场?.证明 ?? []}
        empty="尚无封印（未胜出或已复位）"
      />

      <h2 className="节题">争收集合钉一核口（与争收页页角同源）</h2>
      <Table
        columns={[
          { key: "子号", title: "子号" },
          { key: "争收集合基数", title: "争收集合基数" },
          {
            key: "钉一",
            title: "钉一",
            className: (r) => (r.钉一 ? "通" : "拒"),
            render: (r) => String(r.钉一),
          },
        ]}
        rows={现场?.争收集合核 ?? []}
        empty="无在封封印"
      />

      <h2 className="节题">错码分家（禁与管关闭世代题共用）</h2>
      <Table
        columns={[{ key: "码", title: "错码（28 前缀）" }]}
        rows={(现场?.错码分家 ?? []).map((码) => ({ 码 }))}
        empty="—"
      />

      <h2 className="节题">按子号核证（胜出收号封印空与核对格同屏）</h2>
      {核 ? (
        <>
          <div className="徽章行">
            <span className={核.封印有无 ? "徽章 通" : "徽章 拒"}>
              <span className="徽章键">封印有无</span>
              <span className="徽章值">{核.封印有无 ? "在封" : "胜出收号封印空"}</span>
            </span>
            <span className={核.胜出徽.双亮 ? "徽章 拒" : 核.胜出徽.亮 ? "徽章 通" : "徽章 无"}>
              <span className="徽章键">胜出徽</span>
              <span className="徽章值">{`${核.胜出徽.盏数} 盏`}</span>
            </span>
            <span className="徽章 无">
              <span className="徽章键">争收集合基数</span>
              <span className="徽章值">{核.争收集合基数}</span>
            </span>
            <span className="徽章 无">
              <span className="徽章键">页角同向</span>
              <span className="徽章值">{现场?.在封数 != null ? String(核.封印有无 === (现场.证明.some((r) => r.子号 === 子号 && r.状态 === "在封"))) : "—"}</span>
            </span>
          </div>
          <Table
            columns={[
              { key: "位", title: "核对格" },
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
        <p className="述">该子号不在树，先在争收页备尸。</p>
      )}
    </div>
  );
}
