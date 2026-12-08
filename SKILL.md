---
name: raman-plot
description: "绘制碳材料拉曼单谱（D 带 / G 带，1000–2000 cm⁻¹，含 I_D/I_G 标注）。支持本机 Origin COM 与 headless MATLAB 两条后端；当用户要求把拉曼 txt 数据画成图、批量出图、或改 ID/IG 标注时使用。"
---

# 碳材料拉曼单谱成图（Origin COM / MATLAB headless 双路线）

## ⚠️ 适用范围与局限（先读这一节）

**这个 skill 只适用于碳材料（石墨、石墨烯、碳纳米管、无定形碳等）的 D 带 / G 带拉曼谱。**

| 限制 | 说明 |
|---|---|
| **X 轴固定 1000–2000 cm⁻¹** | 只覆盖 D 带（~1350）和 G 带（~1580）。其他拉曼振动峰——如 Si 520、TiO₂ 144/399/639、MoS₂ 383/408、有机物指纹区 400–1000——**全部落在绘图区间之外，画不出来**。 |
| **只认两个峰** | 拟合固定为「常量基线 + 两个 Gaussian」，峰位约束 D 1280–1450、G 1500–1650。谱上多于两个峰、或峰不在这两个窗口内，结果无意义。 |
| **只报 I_D/I_G** | 不做峰位/半高宽/晶粒尺寸的正式报告，也不做去卷积、分峰归属。 |
| **不是通用拉曼工具** | 换材料（无机氧化物、聚合物、矿物）请另写流程，不要硬套本脚本。 |

真要用于别的材料，需要改 X 轴范围、刻度增量、`raman_fit.py` 里 `recipe_A` 的峰位窗口与峰数，并同步更新所选后端的样式配置。

---

## 先选后端

| 后端 | 环境 | 输出 | 适用场景 |
|---|---|---|---|
| **Python + Origin COM** | Windows；OriginPro 2021 已打开且可见；`pywin32 numpy scipy Pillow` | 300 dpi `.tif` + `.opju` | 本机交互、继续在 Origin 中微调 |
| **Headless MATLAB** | Windows + MATLAB R2026a 已测试；Linux 未实测；Python 3.9+（运行）/3.10+（测试）+ `numpy scipy`；无需 Origin | 300 dpi `.tif` + `.fig` | 无界面服务器、批量自动出图 |

- 两条路径共用 `raman_fit.recipe_A` 和 `raman_fit.sig2`，拟合口径一致。
- MATLAB 只负责绘图；拟合通过 `matlab_fit_bridge.py` 调用现有 Python/SciPy。
- Origin 路径沿用 `origin_plot.py` 的绿色样式；MATLAB 路径按用户提供的参考图校准。**不要自行把两条路径的样式混用。**
- 用户已经定稿样式，**按所选后端直接跑脚本，不重新调样式**。

## 快速开始

### A. Python + Origin COM

```bash
cd <本 skill 目录>
python raman_plot.py <数据.txt> [输出名主干] [x下限] [x上限]
```

默认 X 轴 1000–2000，输出到脚本所在目录：

- **`<名>.tif`** —— 300 dpi，紧凑页边距
- **`<名>.opju`** —— Origin 工程源文件

### B. Headless MATLAB

```bat
D:\MATLAB\R2026a\bin\matlab.exe -batch "addpath('C:\path\to\raman-plot-skill'); matlab_raman_plot('C:\path\to\20261023-1-a.txt','20261023-1-a','OutputDir','C:\path\to\out','PythonExe','C:\path\to\python.exe')"
```

最简调用：

```matlab
matlab_raman_plot('C:\path\to\20261023-1-a.txt')
```

默认输出到**数据文件所在目录**：

- **`<名>.tif`** —— 300 dpi、2470×2093 px、LZW
- **`<名>.fig`** —— 可编辑 MATLAB 图，默认 `openfig` 可见

常用参数：

| 参数 | 默认 | 说明 |
|---|---|---|
| `outputStem` | 数据文件名主干 | 输出文件名主干 |
| `OutputDir` | 数据文件所在目录 | 可指定其他目录 |
| `PythonExe` | `python` | Python/SciPy 拟合桥接器解释器 |
| `XLim` | `[1000 2000]` | X 轴范围 |
| `YLim` | 自动/样例校准 | 可显式覆盖 |
| `ColorIndex` | 自动/样例校准 | 参考色板索引 1–3 |
| `StyleSpec` | `matlab_style_spec.json` | 自定义样式 JSON 文件路径 |
| `Force` | `false` | 仅显式 `true` 时允许覆盖已有 TIF/FIG |

MATLAB 使用 base MATLAB 的 `exportgraphics`、`savefig`，无需额外工具箱。完整样式、阈值和边界见 `MATLAB_BACKEND.md`。

## 交付物规范

| 后端 | 文件 | 规格 |
|---|---|---|
| Origin | `.opju` | Origin 工程，含数据表 + 成图 |
| Origin | `.tif` | 300 dpi，紧凑页边距 |
| MATLAB | `.fig` | 可编辑 MATLAB 图，默认打开可见 |
| MATLAB | `.tif` | 300 dpi，2470×2093 px，LZW，参考图布局 |

### 命名规则：跟 txt 完全一致

**txt 文件叫什么，输出文件就叫什么，只换扩展名，不加 `_v2`/`_check` 之类后缀。**

- `20261023-1-a.txt` → `20261023-1-a.tif` + `20261023-1-a.opju`（Origin）
- `20261023-1-a.txt` → `20261023-1-a.tif` + `20261023-1-a.fig`（MATLAB）
- 脚本默认使用 txt 主干名。需要试参数时另建临时名，验证完删掉，别污染交付目录。

---

## Origin 路线专用说明

### 保存 .opju —— 只能用反斜杠绝对路径

```python
op.save_project(r"<输出目录>\figure.opju")   # 内部把 / 转成 \
```

- `app.Save()` 无参数 → 返回 False，什么都不做
- `app.Save("D:/.../x.opju")` 正斜杠 → 被拼到 `Documents\OriginLab\User Files\` 下，弹「文件正在使用」错误框，且会卡死后续 COM 调用
- LabTalk `save -i` / `doc -s` / `saveas` 全部无效
- 失败可能留下 `*.opju.oggu` 垃圾文件

### 紧凑页边距 —— 必须靠渲染探测

```python
op.trim_page(margin=150)   # 设备单位 1/600 in
```

- 几何 bbox 会切掉刻度标签，必须用真实渲染墨迹框。
- 先改 `page.width/height`，再按物理尺寸重算 `layer` 百分比。
- 迭代 3 次收敛。

### TIF 的 300 dpi

- `expGraph type:=tif` 默认就是 300 dpi。
- `tr1.DPI:=300` 会让整条命令失败。
- 像素尺寸按 `页面英寸 × dpi` 反算，用 `tr1.unit:=2 tr1.Width:=W tr1.Height:=H` 给出。

### Origin 环境前提

- Origin 必须已经打开（OriginPro 2021，可见窗口）。
- 用 `win32com.client.Dispatch("Origin.ApplicationSI")` 连正在运行的实例。
- `GetActiveObject` 报 `com_error -2147221021` 是正常现象。
- 依赖：`pywin32`、`numpy`、`scipy`、`Pillow`。

### Origin 定稿样式

| 项 | 值 |
|---|---|
| X 轴 | 1000–2000，主刻度 500，次刻度 250 |
| Y 轴 | 无刻度、无数值标签，只留轴线 |
| 上轴 + 右轴 | 有轴线、无刻度，形成封闭方框 |
| 线色 | `#CEF297` → LabTalk `206,242,151` |
| 线宽 | `set %C -w 1000` = 2.0 pt |
| 轴标题 | `Raman Shift (cm\+(-1))` / `Intensity (a.u.)`，Arial 22 |
| 图例 | 右上，内容 = 文件名主干，Arial 22，pad=140 |
| ID/IG 标注 | 图例下方 gap=170，Arial 22，`r"I\-(D)/I\-(G)=X.XX"` |

### Origin 关键 LabTalk 坑

- `set %C` 会前进且不复位；颜色/线宽必须一次性交给 `line_plot`。
- 文字对象选项必须写在 `-n` 之前。
- 字体只能用 `-fn Arial` 传入。
- 位置只能用 COM 的 `obj.Left` / `obj.Top`。
- `page.maximize=1` 是新建空图，不是最大化窗口。
- `expGraph` 前必须激活目标图，否则可能静默失败。
- 数据一律走 `PutWorksheet`。
- 残留 `#32770` 模态框会让 COM 调用挂住。

---

## MATLAB 路线专用说明

### 依赖与调用

- MATLAB R2026a（已测试），base MATLAB 即可。
- Python 3.9+（运行）/3.10+（测试），`numpy scipy`；Pillow 仅测试/预览需要。
- 使用 `matlab -batch` headless 调用，不依赖 Origin 或桌面交互。

### 输出与覆盖保护

- 默认输出到数据文件同目录。
- 拟合前同时检查 `.tif` 和 `.fig`；任一存在且未显式 `Force`,true，都会失败。
- 失败时不留下 0 字节或半成品输出。
- `.fig` 保存前会切为 `Visible='on'`，默认 `openfig` 可直接编辑。

### MATLAB 样式

- 2470×2093 px、300 dpi、LZW。
- Arial 22 pt，X/Y 标题、刻度、图例和标注统一字号。
- X 轴 1000–2000，主刻度 500、次刻度 250，刻度向外；Y 轴无刻度，上/右轴无刻度但保留方框。
- 主线 2.0 pt，参考色板 `#FF44AB`、`#8E9CFF`、`#82D0FF`。
- 图例右上、无边框；长文件名会按确定性规则换行，再按 20/18/16/14 pt 回退。
- 逐样例 Y 范围、图例横向偏移和标注高度在 `matlab_style_spec.json` 中校准。

### MATLAB 科学校验

- 目标峰必须超过数值噪声下限，且拟合振幅 SNR ≥ 5。
- 拟合后扫描 1000–2000 cm⁻¹ 残差；宽度 ≥5 cm⁻¹ 且 prominence 超过 `max(50×残差噪声, 0.05×较小目标峰高, 1e-6×数据跨度)` 的结构化残余峰会触发拒绝。
- 弱但可分辨的峰可接受；缺 D/G、纯噪声和显著多峰歧义会明确失败。
- 不承诺检测无独立局部极大值的肩部成分；这类谱需要更合适的模型。

### MATLAB 重叠检查

- 临时隐藏图例和标注，渲染探测图并统计原位置暗像素。
- 标注高度和长文件名图例布局会自动尝试安全候选。
- 所有候选都失败时停止出图，不强行生成。

---

## 拟合口径（只用来读峰高）

- 全谱 + 常量基线（自由参数）+ 两个 Gaussian。
- 峰位约束：D 1280–1450，G 1500–1650；FWHM D 40–400，G 30–200。
- `ID/IG = hD / hG`（从基线算起的峰高，不是面积比）。
- 图上不画任何拟合曲线，只画原始谱。

## 报数规则

两位有效数字，四舍六入五成双（banker's rounding），用 `raman_fit.sig2()`。
例：0.6790 → 0.68，0.5486 → 0.55，0.125 → 0.12。

口径必须在报告里写明，因为换窗口/基线/线型，`ID/IG` 最多能差约 20%。

## 数据安全

- **绝不覆盖已有输出。** Origin 的 `.opju` 默认拒绝覆盖；MATLAB 的 `.tif`/`.fig` 默认同时拒绝覆盖。
- Origin 当前 TIF 导出逻辑可能替换同名 `.tif`，重要文件先备份或使用新输出名。
- 若当前 Origin 工程里有用户手工建的页面（例如 `Book1`），**绝对不能删**。脚本只清理除 `KEEP_PAGE` 外的工具页面。
- 不修改用户已有 Origin 工程或 fixtures。

## 出图前必须做视觉验证

**最终出图之前，一定要确认图例和标注没有压在曲线上。**

- Origin 使用 `op.check_overlap(names=("Legend", "idig_text"))`。
- MATLAB 使用内置残差/重叠探测，失败即停止。
- 自动自检只判断压线，判断不了“挤不挤”。出图后仍应打开 TIF 目视检查：
  - 图例文字是否被右边框切掉；
  - 标注和峰顶距离是否足够；
  - X=2000 刻度标签是否被裁。

Origin 的顺序坑：`trim_page()` 改了页面尺寸后，必须重摆图例和标注，再 `check_overlap`，最后导出。

## 出图后必须问用户是否满意

1. 出完图先问用户满不满意，不要自己认定完成。
2. 用户说满意 → 交付 `.tif` + `.opju`（Origin）或 `.tif` + `.fig`（MATLAB）。
3. 用户不满意/要微调：
   - Origin：打开 `.opju` 让用户自己拖；
   - MATLAB：打开 `.fig` 让用户编辑。
4. 用户调完再反馈，必要时把调整值回写进脚本或 `matlab_style_spec.json`。

## 文件

- `raman_plot.py` —— Python/Origin 通用成图入口
- `origin_plot.py` —— Origin COM 封装类 `OriginPlot`
- `raman_fit.py` —— 拟合与报数，`recipe_A` / `recipe_B` / `sig2`
- `matlab_raman_plot.m` —— Headless MATLAB 渲染入口
- `matlab_fit_bridge.py` —— Python/SciPy 拟合 JSON 桥接器
- `matlab_style_spec.json` —— MATLAB 参考图样式与逐样例校准
- `MATLAB_BACKEND.md` —— MATLAB 用法、验证、阈值与已知差异
- `tests/test_matlab_backend.py` —— MATLAB 后端集成回归测试

## 批量出图

- Origin：对每个文件调一次 `raman_plot.py`。每次会清掉除 `KEEP_PAGE` 外的 Origin 页面，已导出的 TIF/OPJU 文件不受影响。
- MATLAB：可在同一 MATLAB 进程循环调用 `matlab_raman_plot`；每次输出独立，不删除前一张 FIG。

## 验证

```bash
python -m unittest discover -s tests -v
```

测试覆盖双峰拟合、headless 导出、300 dpi/LZW、FIG 可见性、默认目录、覆盖保护、弱 SNR、宽峰、缺峰/纯噪声/三峰拒绝和长文件名回退。外部 fixtures 不可用时会自动跳过对应用例。开发自测不替代独立验收。

## 示例结果（口径 A，碳材料）

| 文件 | ID/IG |
|---|---|
| 20261023-1-a | 0.68 |
| 20261023-1-b | 0.66 |
| 20261029-1-a | 0.93 |
| 20261029-1-b | 0.90 |
| 20261029-2-a | 0.42 |
| 20261029-2-b | 0.55 |
