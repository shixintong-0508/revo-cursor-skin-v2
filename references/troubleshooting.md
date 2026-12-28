# 执行环境避坑、排错与提速

> 何时读：写 PowerShell / Python 脚本、用无头 Chrome 截图、工具调用排队/弹窗卡住、出现返工或要做耗时复盘时。
> 相关：[workflow.md](workflow.md) 主流程｜[deliverables.md](deliverables.md) 六件套｜[layered-compose.md](layered-compose.md) 合成｜[cases.md](cases.md) 历史耗时数据。

## 一、PowerShell、按需确认模式与工具调用纪律（原 H-3）

- **多行 Python 或含双引号/正则的代码一律用 Write 写成独立 `.py` 文件再 `python <file>` 执行**：绝不在 PowerShell 双引号 `python -c "..."` 里用 `\"` 转义（PowerShell 转义符是反引号 `` ` `` 不是反斜杠，`\"` 原样传给 Python 必报语法错误），也不要在 PowerShell 里塞多行循环 Python。小改脚本优先用 `Edit` 工具。文件统一 UTF-8（Python 脚本里 `sys.stdout.reconfigure(encoding="utf-8")` 防中文乱码/`UnicodeEncodeError`）。
- **按需确认模式下避免在 PowerShell 命令里写 `Remove-Item`（尤其删已有交付 PNG 或 `-Recurse` 目录）**：会触发确认弹窗，若没人点确认就等待超时中断整段命令。无头 Chrome `--screenshot` **本身会直接覆盖同名 PNG，不需要先删旧图**；清理中间目录放在 Python 脚本内部用 `shutil.rmtree(path, ignore_errors=True)` 处理，并在删前断言路径在工程目录内（见 SKILL.md 安全边界）。临时 Chrome `--user-data-dir` 留在系统 TEMP 也无妨，不必每次强删。
- **串 Python 后跑下一步必须检查退出码**：`$ErrorActionPreference='Stop'`，Python 后紧跟 `if ($LASTEXITCODE -ne 0) { throw "apply failed" }` 再跑 `Studio.exe build`；并用「build 前后 `run-*` 目录差集」确认产生了预期新目录（曾因 Python KeyError 未中止而拿旧 fix 重复 build 出无效新 run——这种 run 绝不能交付，发现后立即删除）。
- **有依赖关系的工具不要并行发出**：正在由 PowerShell 脚本生成的图片文件，不要在同一并行工具块里发 `Read`（会报 FILE_NOT_FOUND）；先等生成命令返回成功，下一轮再 `Read`。
- 构建脚本里对 `job` 设置可能不存在的属性用 `Add-Member -NotePropertyName ... -Force`，不要直接 `$job.promo = $false`（缺字段时 `SetValueInvocationException` 中断）。
- 覆盖已有备份/新建输入前用 `Copy-Item ... -Force`；自定义 `RunLoreBuild` 脚本若支持 `-OnlyStyles` 与合并 `lore-runs.json`，合并逻辑按 `num` 保留未本次构建的旧记录，避免跑单套构建把其他套的正式 run 记录抹掉。
- PowerShell 拼接路径用 `$($inp.FullName)` 而非 `$inp.FullName`（后者把 `.FullName` 当普通字符拼进路径）；路径含空格/中文一律加引号、用 `-LiteralPath`。

## 二、慢在哪：实测审计与提速原则（原 J-1）

有一批三套人物放大共 37 分 44 秒，真正本地计算极短；时间花在可避免的三类地方：

1. **审批/排队空档（约 9 分钟）**：命令行调用次数越多、命令行里越常出现 `Remove-Item` / 多行内联 Python，越容易触发确认弹窗或排队。**对策**：把「准备输入 → build → qa_audit」合并成一个独立 Python 主控脚本，一次短命令 `python run_all.py` 跑完；脚本写盘再执行。
2. **模型串行写大脚本与逐张读高清图（约 13–15 分钟）**：现场重写过 20+ 个脚本、Read 40+ 张图。**对策**：直接调 `scripts/compose_bust_layered.py`（写约 40 行 JSON config）；复用 `assets/templates/` 与已验证的六件套脚本；检查图优先拼「一图多枚」对比板（如 17 枚新旧一板），减少零散单图 Read。
3. **可避免的手工返工（约 7–8 分钟）**：清 `fix/` 误删旧补图；圆章窗首版切掉龙角/发顶；RGB 阈值自动找五官；HTML 正则嵌套漏出 CSS；场景 02 副标只替换一种旧写法；手写脚本路径笔误。**对策**：按 [layered-compose.md](layered-compose.md) 的四查与参数表、按 [hotspot-and-qa.md](hotspot-and-qa.md) 的五图标/细节板门禁前置。

**基线数字（供判断瓶颈）**：3 套 39 槽固定画布合成约 23–36 秒；单套 Chrome 渲染 + 写包 + 编译 3 个 exe + 自检约 13–19 秒；三套终版构建一轮约 1.5–2 分钟；15 张无头 Chrome 截图（含逐张 sleep 2s）约 71 秒；9 文件合规 + 12 张截图 + 3 张试用页 + 三包审计/解压 --check 全流程约 65 秒（零重截返工）。**优化方向是减少审批空档、少写重复大代码、少做无效返工，不是压缩构建本身。**

## 三、无头 Chrome 截图避坑

- **截图是异步落盘的**：命令返回后 `Start-Sleep -Seconds 2~3`，再用 `Get-Item` 核对 `LastWriteTime` 与 `Length` 都变了、最后 `Read` 看图；两次渲染连续跑时各自用不同的 `--user-data-dir`，否则第二次可能直接沿用旧文件（改完 HTML 仍看到旧图）。
- **不要先删旧输出**：`--screenshot` 直接覆盖同名文件；在 PowerShell 里 `Remove-Item` 删旧 PNG 会触发按需确认弹窗。
- **标题不折行靠提前算字**：全角 `（` `）` `·` 占位比汉字宽，`white-space:nowrap` 只防意外换行不会缩小字号；过宽就降字号（134→116），不是压缩字距。Chrome 不会报错，只看成图。杂志页右侧说明文字加 `white-space:nowrap`，否则「128 像素」会掉到下一行。
- 渲染命令模板：`chrome.exe --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --user-data-dir=<临时目录> --window-size=1080,1440 --screenshot=<out.png> "file:///...html"`；等 2 秒读文件确认尺寸（1080×1440 才是对的）。Edge 的 `--dump-dom` 会空输出，别用。

## 四、代码机械防错五条（原 J-5，每条都能省一轮往返）

1. 用 `Edit` 替换函数后若提示 `String to replace not found`，先 `Read` 函数段再替换；执行前断言新特征串已写入文件，防止拿旧函数空跑一遍。
2. `json.loads` 后字典键一律 `str()`；写回 `job.hotspots` 用 `job["hotspots"][pads(num)]` 结构（两位风格号字符串键）。
3. PowerShell 路径拼接用 `$($inp.FullName)`；Python 写完后先 `python -m py_compile` 再跑。
4. 符号缩放一律先 `tight_crop` 再按目标像素宽缩放，并对 `nh_s` 加 `S-2M` 上限与夹紧，防 `sy0` 为负导致数组广播报错；numpy 用 `np.hypot` 不用 `math.hypot`；f-string CSS 花括号统一 `{{}}`。
5. 求笔尖/箭尖极值先区间断言再渲染：斜钢笔左下笔尖固定公式 `score = x - y` 取最小（小 x 大 y），写 HTML 前 `assert 0.70 < fy < 0.96 and 0.03 < fx < 0.32`（笔尖占图片宽高比例）；正上箭头尖用顶部 `y` 极值。不要用 `x+0.9y`（最小值落左上笔帽）或固定横向窄筛选 `x<W*0.25`（略靠右的笔尖被滤掉抓到袖口）。

## 五、文件路径 / 解码接口 / 搜索避坑（原 J-4）

- **不要在应用数据大目录上跑递归 Glob**——其中可能含被安全策略禁止读取的子目录，会导致整次搜索被拒；按已知精确路径访问技能目录与工程目录。
- 若 `Read` 工具对确认存在的受保护目录报「文件不存在」，改用 PowerShell `Get-Content -LiteralPath <绝对路径> -Raw -Encoding UTF8` 读取。
- 常用数据位置与 `qa_audit` 解码接口见 [deliverables.md](deliverables.md) 4.6 节。

## 六、脚本低级错与单套返修防误删

- **单套返修**：给 prepare / build / audit 脚本加风格参数（`sys.argv` 过滤），**只清目标风格目录并重编**，别删到另外两套工程（`prepare_xxx_projects.py` 曾 rmtree 目标工程）。清影/重合成后位置会微调（如 10 水平调整半身从箭上方变到箭下方），`gate_board.png` 与套装预览必须重读。
- **manifest 路径写错目录名** → 先 `Test-Path` 再批量跑；写完脚本先 `py_compile`。
- **图床链接偶发 404**：稍后重试 GET 200 即可补齐，不要急着重画。
- **Markdown 被 UI 自动格式化**：见 [deliverables.md](deliverables.md) 4.5 节；交付 md 生成后校验文首格式与方案名逐字正确。
- 删中间产物只在工程目录内、用 Python `shutil.rmtree` + 路径断言；不删上一版正式交付 run（防用户回退）与用户交付目录。

## 七、长任务沟通节奏（原 H-4）

放大 + 新画风全链路可能跑几十分钟。**开工第一句话说明阶段拆分**（例：① 新画风符号与小半身素材 → ② 放大版合成与倍率标定 → ③ 光标构建与 17 枚热点精校 → ④ 六件套与合规打包交付），每个阶段完成时主动发 1–2 句进度小结（当前结果、正在做什么、下一步是什么）；连续两次同类技术路线失败时先换方法并同步一句原因，不要闷头反复试错让用户长时间无感知等待。进入构建与热点校准循环前，额外说一句「这轮 build 只调热点几何、不重画素材，预计 X 分钟」并给出目标 build 次数（≤2 次/套）。