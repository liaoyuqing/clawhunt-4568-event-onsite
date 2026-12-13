# 关键页面截图（Playwright / Chromium，桌面 1440×900，手机 375×812）

| 文件 | 页面 | 画面要点 |
| --- | --- | --- |
| 01-desktop-dashboard.png | 桌面 · 总览 | 到岗缺口 2、未解决 3、紧急 1；紧急阻塞项显示负责人周予安；今日 3 个班次。 |
| 02-desktop-materials-purchase.png | 桌面 · 主办方采购清单 | 仅 2 项主办方备货；选手自备的参赛项目海报不在此清单。 |
| 03-desktop-materials-setup.png | 桌面 · 布展核对表 | 5 项全部物料；参赛项目海报标注「选手自备」，可做保管人交接。 |
| 04-desktop-shifts.png | 桌面 · 岗位与班次 | 3 个班次与缺岗提示；排人、换班表单。 |
| 05-desktop-assets.png | 桌面 · 素材库与版本 | 群二维码 v1/v2 均审核通过，展示 sha256 与旧版下载；权益交付图仅 approved 版本可选。 |
| 06-desktop-impact-open.png | 桌面 · 影响清单（待处理） | 群二维码 v2 发布后，两张海报各生成一条待处置影响项。 |
| 07-desktop-impact-closed.png | 桌面 · 影响清单（已关闭） | B 重出、A 重印，待处理 0，清单关闭。 |
| 08-desktop-issues.png | 桌面 · 现场问题 | 紧急问题置顶；试播自动生成的缺件问题；完成须填措施与确认人。 |
| 09-mobile-home.png | 手机 · 首页 | 竖屏入口：我的班次 / 试播勾选 / 现场问题，紧急阻塞项可见。 |
| 10-mobile-shifts.png | 手机 · 我的班次 | 只显示本人班次、任务、职责与接手人沈既明。 |
| 11-mobile-devices.png | 手机 · 试播勾选 | 投影仪缺件可勾选并查看自动生成的问题，调音台未试播。 |
| 12-mobile-issues.png | 手机 · 现场问题工作台 | 紧急问题置顶；完成与交班表单在竖屏可用。 |

截图取自 `python -m app.seed --fixture evt06_demo --reset` 的演示数据，按文档步骤发布群二维码 v2 后拍摄。