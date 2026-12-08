# raman-plot-skill

碳材料拉曼单谱（D 带 / G 带，1000–2000 cm⁻¹）绘图与 `I_D/I_G` 标注工具，提供两条后端：

- **Python + Origin COM**：Windows 本机操作，输出 300 dpi TIF 和可继续编辑的 Origin 工程 `.opju`。
- **Headless MATLAB**：无界面服务器运行，输出 300 dpi TIF 和可编辑 MATLAB 图 `.fig`；拟合仍由现有 Python/SciPy 完成。

两条路径共用 `raman_fit.recipe_A` 的 D/G 拟合与 `raman_fit.sig2` 报数口径。

---

## ⚠️ 请先读：适用范围与局限

**这个 skill 只适用于碳材料的 D 带 / G 带拉曼谱。它不是通用拉曼绘图工具。**

| 限制 | 说明 |
|---|---|
| **X 轴固定 1000–2000 cm⁻¹** | 只覆盖 **D 带（~1350 cm⁻¹）** 和 **G 带（~1580 cm⁻¹）**。其他拉曼振动峰不在绘图所选区间内。 |
| **只认两个峰** | 拟合固定为「常量基线 + 两个 Gaussian」，峰位约束 D 1280–1450、G 1500–1650。 |
| **只报 I_D/I_G** | 不做峰位/半高宽/晶粒尺寸的正式报告，不做去卷积与分峰归属。 |
| **额外峰/缺峰有校验** | MATLAB 桥接器会拒绝缺 D/G、纯噪声和显著结构化残余峰；具体阈值与边界见 [MATLAB_BACKEND.md](MATLAB_BACKEND.md)。 |

要用于其他材料，需要调整 X 轴范围、刻度增量、峰位窗口与峰数，并同时更新 Python/Origin 和 MATLAB 的样式配置。

---

## 选择后端

| 需求 | Python + Origin COM | Headless MATLAB |
|---|---|---|
| 运行环境 | Windows + 已打开的 OriginPro 2021 | Windows 已测试；Linux 未实测（代码含非 Windows 分支） |
| 是否需要 Origin | 是 | 否 |
| 是否需要 Python/SciPy | 是 | 是，拟合由 Python/SciPy 完成 |
| 可编辑源文件 | `.opju` | `.fig` |
| 适合场景 | 本机交互、继续在 Origin 中微调 | 无界面服务器、批量自动出图 |
| 当前样式 | `origin_plot.py` 中的低饱和绿 `#CEF297` | 按用户提供的 Origin 参考图校准，见 [MATLAB_BACKEND.md](MATLAB_BACKEND.md) |

两条路径的样式配置各自独立；MATLAB 路径用于复现用户提供的参考图，不要求与旧 Origin 脚本的绿色样式逐字节一致。

---

## 它能做什么

```text
两列 txt ──► Python/SciPy D/G 拟合 ──► 选择后端
                                      ├─ Origin：TIF + .opju
                                      └─ MATLAB：TIF + .fig
```

- 图上只画原始谱，不画拟合曲线。
- 自动标注 `I_D/I_G`。
- 出图前检查图例和标注是否压在曲线/坐标轴上；无法避开时明确失败。
- MATLAB 输出为 300 dpi、2470×2093 px、TIFF LZW，可编辑 FIG 默认打开可见。
- MATLAB 默认拒绝覆盖已有 TIF/FIG；Origin 默认保护 `.opju`，同名 TIF 可能被替换，重要文件请先备份。

---

## 环境要求

| 项 | Python + Origin COM | Headless MATLAB |
|---|---|---|
| MATLAB | 不需要 | **R2026a 已测试**；使用 base MATLAB 的 `exportgraphics`、`savefig`，无需额外工具箱 |
| Origin | **OriginPro 2021，已打开且窗口可见** | 不需要 |
| Python | 3.9+ | 3.9+ |
| Python 包 | `pywin32 numpy scipy Pillow` | `numpy scipy`；测试/预览另需 `Pillow` |
| 系统 | Windows | 已测试 Windows；headless 调用不依赖桌面交互 |

运行拟合桥接需要 Python 3.9+；完整测试套件需要 Python 3.10+（测试使用 `TemporaryDirectory(ignore_cleanup_errors=True)`）。

Origin 路径必须先手动打开 Origin。脚本用 `win32com.client.Dispatch("Origin.ApplicationSI")` 连接正在运行的实例，不会自己启动隐藏进程。

---

## 快速开始

### A. Python + Origin COM

```bash
# 1. 安装依赖
pip install pywin32 numpy scipy Pillow

# 2. 打开 OriginPro 2021，保持窗口可见

# 3. 出图（txt 是两列 ASCII：拉曼位移、强度）
python raman_plot.py 20261023-1-a.txt
```

默认输出到脚本所在目录：

- `20261023-1-a.tif` —— 300 dpi 图
- `20261023-1-a.opju` —— Origin 工程源文件

参数：

```bash
python raman_plot.py <数据.txt> [输出名主干] [x下限] [x上限]
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `数据.txt` | 必填 | 两列 ASCII，空格或制表符分隔；x 升/降序均可，脚本会排序 |
| `输出名主干` | txt 主干名 | 只换扩展名，不加后缀 |
| `x下限` / `x上限` | 1000 / 2000 | 临时覆盖 X 轴范围 |

覆盖保护：同名 `.opju` 默认跳过保存，只有显式 `--force` 才覆盖。当前 Origin 导出逻辑可能替换同名 `.tif`，重要文件请先备份或使用新输出名。

### B. Headless MATLAB

```bat
D:\MATLAB\R2026a\bin\matlab.exe -batch "addpath('C:\path\to\raman-plot-skill'); matlab_raman_plot('C:\path\to\20261023-1-a.txt','20261023-1-a','OutputDir','C:\path\to\out','PythonExe','C:\path\to\python.exe')"
```

最简调用（默认输出到数据文件所在目录）：

```matlab
matlab_raman_plot('C:\path\to\20261023-1-a.txt')
```

输出：

- `<stem>.tif` —— 300 dpi、2470×2093 px、LZW
- `<stem>.fig` —— 可编辑 MATLAB 图，默认 `openfig` 可见

MATLAB 参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `dataFile` | 必填 | 两列数据文件 |
| `outputStem` | 数据文件名主干 | 输出文件名主干 |
| `OutputDir` | 数据文件所在目录 | 可指定其他目录 |
| `PythonExe` | `python` | Python/SciPy 拟合桥接器解释器 |
| `XLim` | `[1000 2000]` | X 轴范围 |
| `YLim` | 自动/样例校准 | 可显式覆盖 |
| `ColorIndex` | 自动/样例校准 | 参考色板索引 1–3 |
| `StyleSpec` | `matlab_style_spec.json` | 自定义样式 JSON 文件路径 |
| `Force` | `false` | 仅显式 `true` 时允许覆盖已有 TIF/FIG |

覆盖保护：拟合前检查 TIF 和 FIG；任一已存在且未显式 `Force`,true，都会停止并不产生半成品。

---

## 数据格式

```text
2500.8	594.5
2499.3	601.2
...
500.5	2462.0
```

两列、无表头、空格或制表符分隔。第一列拉曼位移（cm⁻¹），第二列强度（a.u.）。脚本会排序并忽略无法解析的行。

---

## 交付物规范

| 后端 | 文件 | 规格 |
|---|---|---|
| Origin | `<名>.opju` | Origin 工程，含数据表和成图 |
| Origin | `<名>.tif` | 300 dpi，紧凑页边距 |
| MATLAB | `<名>.fig` | 可编辑 MATLAB 图，默认打开可见 |
| MATLAB | `<名>.tif` | 300 dpi，2470×2093 px，LZW，参考图布局 |

MATLAB 的页面边距和逐样例布局按用户提供的参考图校准，详见 [MATLAB_BACKEND.md](MATLAB_BACKEND.md)。

---

## 拟合口径

- 全谱 + **常量基线**（自由参数）+ 两个 Gaussian。
- 峰位约束：D 1280–1450，G 1500–1650；FWHM D 40–400，G 30–200。
- `I_D/I_G = h_D / h_G`（**从基线算起的峰高**，不是面积比）。
- **图上不画任何拟合曲线**，拟合只是为了读出峰高。
- 报数保留**两位有效数字**，四舍六入五成双（`raman_fit.sig2()`）：0.6790 → 0.68，0.5486 → 0.55。
- MATLAB 桥接器额外检查峰高数值下限、拟合振幅 SNR 和 1000–2000 cm⁻¹ 的结构化残差，避免缺峰或明显多峰时输出伪比值。

口径必须在报告里写明；换窗口、基线或线型，`I_D/I_G` 最多可差约 20%。

---

## 验证

```bash
python -m unittest discover -s tests -v
```

测试覆盖 Python/SciPy 拟合桥、headless MATLAB 导出、300 dpi/LZW、FIG 可见性、默认输出目录、覆盖保护、弱 SNR、宽峰叠加、缺峰/纯噪声/三峰拒绝和长文件名图例回退。外部真实 fixtures 不可用时会自动跳过对应用例。

独立验收记录与剩余边界见 [MATLAB_BACKEND.md](MATLAB_BACKEND.md)。开发自测不替代独立验收。

---

## 文件

| 文件 | 作用 |
|---|---|
| `raman_plot.py` | Python/Origin 入口：读数据 → 拟合 → 建图 → 视觉验证 → TIF + `.opju` |
| `origin_plot.py` | `OriginPlot` 类，Origin COM/LabTalk 封装 |
| `raman_fit.py` | 拟合与报数，`recipe_A` / `recipe_B` / `sig2` |
| `matlab_raman_plot.m` | Headless MATLAB 渲染入口 |
| `matlab_fit_bridge.py` | 调用现有 Python/SciPy 拟合并输出 JSON |
| `matlab_style_spec.json` | MATLAB 参考图样式与逐样例校准参数 |
| `MATLAB_BACKEND.md` | MATLAB 用法、阈值、验证与已知差异 |
| `tests/test_matlab_backend.py` | MATLAB 后端集成回归测试 |
| `SKILL.md` | 给 AI agent 用的双后端操作说明与 Origin 踩坑表 |

---

## 给 AI agent 用

把 `SKILL.md` 放进 agent 的 skills 目录（例如 `~/.dsh/skills/raman-plot/SKILL.md`）。Agent 应根据运行环境选择 Origin 或 MATLAB 后端，并遵守：

- 出图前必须做视觉验证，图例/标注不能压在曲线上。
- 不覆盖已有输出；需要新名字时先确认。
- 交付 TIF 和对应源文件（`.opju` 或 `.fig`）。
- 出图后询问用户是否满意，不自行宣称验收通过。

---

## Origin 已知坑（详见 SKILL.md）

| 坑 | 现象 |
|---|---|
| `app.Save()` 无参数 | 返回 False，什么都不做 |
| `app.Save("D:/.../x.opju")` 正斜杠 | 路径被拼到 `Documents\OriginLab\User Files\`，可能弹窗卡死 |
| `tr1.DPI:=300` | `expGraph` 失败；TIF 默认即 300 dpi |
| `o.Show = False` | 对 `expGraph` 无效；重叠检测需改坐标 |
| `trim_page()` 后再摆图例 | 必须按新页面尺寸重算图层并重摆对象 |
| `expGraph` 静默失败 | 导出前需激活目标图页面 |
| 残留 `#32770` 模态框 | COM 调用可能挂住 |

## License

MIT
