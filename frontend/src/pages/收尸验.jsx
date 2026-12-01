import React, { useEffect, useState } from "react";
import { 取 } from "../api.js";
import Table from "../Table.jsx";

export default function 收尸验() {
  const [v, setV] = useState(null);
  const [pid, setPid] = useState("");
  const [err, setErr] = useState("");
  const reload = () =>
    取("/收尸验" + (pid ? `?进程号=${encodeURIComponent(pid)}` : ""))
      .then(setV)
      .catch((e) => setErr(String(e.message || e)));
  useEffect(() => {
    reload();
  }, []);
  const 摘要 = v
    ? [
        { 项: "valid", 值: String(v.valid) },
        { 项: "口径", 值: v.口径 },
        { 项: "争收臂", 值: v.争收臂 },
        { 项: "僵尸数", 值: v.僵尸数 },
        { 项: "待收数", 值: v.待收数 },
        { 项: "有效收号总数", 值: v.有效收号总数 },
      ]
    : [];
  const 列号 = (arr) => (arr || []).map((x) =>
    typeof x === "string" ? { 进程号: x } : x
  );
  const 幽灵 = 列号(v?.幽灵僵尸无队);
  const 多队 = 列号(v?.队列无对应僵尸);
  const 双收 = 列号(v?.双有效收号);
  const 无账 = 列号(v?.已收无有效账);
  const 挂账 = 列号(v?.待收僵尸挂账);
  const 孤戳 = 列号(v?.孤租约戳);
  const 无封 = 列号(v?.已收无封印);
  const 孤封 = 列号(v?.孤封印);
  return (
    <div>
      <h1 className="题">收尸验</h1>
      <p className="述">
        核对僵尸态、收割队列、有效收尸账同票：幽灵僵尸无队 / 队列无对应僵尸 / 双有效收号 /
        已收无有效账 / 待收挂账 / 孤租约戳 → valid=false。清态只许一次，有效收号恒一。
      </p>
      {err && <pre className="码">{err}</pre>}
      <div className="行">
        <input
          value={pid}
          onChange={(e) => setPid(e.target.value)}
          placeholder="焦点僵尸号（可空）"
        />
        <button className="次" onClick={reload}>刷新校验</button>
      </div>
      <h2 className="节题">校验摘要</h2>
      <Table
        columns={[
          { key: "项", title: "项" },
          {
            key: "值",
            title: "值",
            className: (r) => (r.项 === "valid" ? (r.值 === "true" ? "通" : "拒") : ""),
          },
        ]}
        rows={摘要}
        empty="尚未校验"
      />
      <h2 className="节题">核对位</h2>
      <Table
        columns={[
          { key: "位", title: "核对位" },
          { key: "值", title: "值", className: (r) => (r.值 === "True" ? "通" : "拒") },
        ]}
        rows={v ? Object.entries(v.核对位).map(([位, x]) => ({ 位, 值: String(x) })) : []}
        empty="尚未校验"
      />
      <h2 className="节题">异常清单（全空才 valid）</h2>
      <Table
        columns={[{ key: "类", title: "类" }, { key: "进程号", title: "进程号/明细" }]}
        rows={[
          ...幽灵.map((r) => ({ 类: "幽灵僵尸无队", 进程号: r.进程号 })),
          ...多队.map((r) => ({ 类: "队列无对应僵尸", 进程号: r.进程号 })),
          ...双收.map((r) => ({ 类: "双有效收号（破口径）", 进程号: `${r.僵尸进程号} ×${r.n}` })),
          ...无账.map((r) => ({ 类: "已收无有效账", 进程号: r.进程号 })),
          ...挂账.map((r) => ({ 类: "待收僵尸挂账", 进程号: r.进程号 })),
          ...孤戳.map((r) => ({ 类: "孤租约戳", 进程号: r.进程号 })),
          ...无封.map((r) => ({ 类: "已收无封印（胜出封印空）", 进程号: r.进程号 })),
          ...孤封.map((r) => ({ 类: "孤封印（未胜出挂封印）", 进程号: r.进程号 })),
        ]}
        empty="无"
      />
      {v?.焦点核证 && (
        <>
          <h2 className="节题">焦点核证（{pid}）</h2>
          <Table
            columns={[{ key: "项", title: "项" }, { key: "值", title: "值" }]}
            rows={[
              { 项: "态", 值: v.焦点核证.态 },
              { 项: "有效收号数", 值: v.焦点核证.有效收号数 },
              {
                项: "胜出摘要",
                值: v.焦点核证.胜出摘要
                  ? `${v.焦点核证.胜出摘要.胜出进程号} · ${v.焦点核证.胜出摘要.收号}`
                  : "无",
              },
              { 项: "valid", 值: String(v.焦点核证.valid) },
            ]}
          />
        </>
      )}
    </div>
  );
}
