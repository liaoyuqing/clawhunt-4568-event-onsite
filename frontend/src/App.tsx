import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import Dashboard from "./pages/Dashboard";
import Materials from "./pages/Materials";
import Assets from "./pages/Assets";
import Impact from "./pages/Impact";
import Shifts from "./pages/Shifts";
import MyShifts from "./pages/MyShifts";
import Devices from "./pages/Devices";
import Issues from "./pages/Issues";

const desktopNav = [
  ["/", "总览"],
  ["/materials", "物料两张清单"],
  ["/shifts", "岗位排班"],
  ["/assets", "素材库"],
  ["/impact", "替换影响清单"],
  ["/issues", "现场问题"],
];

const mobileNav = [
  ["/m/shifts", "🎫", "我的班次"],
  ["/m/devices", "📺", "试播勾选"],
  ["/m/issues", "🚨", "现场问题"],
  ["/m/home", "🏠", "首页"],
];

export default function App() {
  const location = useLocation();
  const isMobile = location.pathname.startsWith("/m/");
  return (
    <>
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <span className="brand-mark">现</span>
            <span className="name">现场运行台 · EVT-06</span>
          </div>
          <nav className="nav">
            {desktopNav.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === "/"}>{label}</NavLink>
            ))}
          </nav>
          <span className="spacer" />
          <span className="env-pill">{isMobile ? "手机竖屏 · 现场" : "桌面 · 指挥席"}</span>
        </div>
      </header>
      <main className="shell">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/materials" element={<Materials />} />
          <Route path="/shifts" element={<Shifts />} />
          <Route path="/assets" element={<Assets />} />
          <Route path="/impact" element={<Impact />} />
          <Route path="/issues" element={<Issues desktop />} />
          <Route path="/m/home" element={<Dashboard mobile />} />
          <Route path="/m/shifts" element={<MyShifts />} />
          <Route path="/m/devices" element={<Devices />} />
          <Route path="/m/issues" element={<Issues />} />
          <Route path="*" element={<div className="empty">页面不存在</div>} />
        </Routes>
        <div className="foot">EVT-06 · 现场岗位 / 物料 / 现场问题 / 内容素材库 · 数据来自本机 API</div>
      </main>
      <nav className="mobile-tabs">
        {mobileNav.map(([to, icon, label]) => (
          <NavLink key={to} to={to}>
            <span className="icon">{icon}</span>
            {label}
          </NavLink>
        ))}
      </nav>
    </>
  );
}
