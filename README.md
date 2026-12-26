# EasyDesktop - 您的桌面伴侣

✨ **让整洁桌面与高效操作完美共存** ✨  

**隐藏桌面图标，但不隐藏便捷性！** EasyDesktop 是一款创新的桌面增强工具，让您在保持桌面整洁美观的同时，快速访问桌面文件。只需将鼠标移至屏幕左下角，即可呼出智能文件面板！

![主界面](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/main_show.png)

## 🔧 开发信息
 软件使用pywebview开发，界面使用html+css+js实现，实际操作（如打开文件、新建文件等）由python实现（js通过pywebview调用）
 

 特别感谢[@CassianVale](https://gitee.com/ALX4890)对代码进行了模块化重构
 
 特别感谢[@achilng](https://gitee.com/achilng)为项目添加了应用组功能！



## ✨ 核心功能

### 🖥️ 快捷呼出与布局
- **快捷触发**：鼠标移到指定位置或按下快捷键（可自定义）即可呼出面板
- **双视图模式**：网格布局（默认）与列表布局自由切换
- **深度文件操作**：
  - 新建文件（docx/xlsx/pptx/txt/文件夹）
  - 重命名/删除文件
  - 粘贴剪切板文件（支持资源管理器复制内容）
  - 单击打开文件，双击在资源管理器显示
  - 单击进入文件夹，双击在资源管理器打开

### 🔍 极速查找
- **智能过滤**：输入文件名、拼音首字母或全拼实时搜索
- **模糊匹配**：忽略大小写和标点符号
- **快速搜索**：在当前目录进行快速搜索
![文件搜索](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/search_show.gif)

### 🔍 排序自定义
- **拖动排序**：可根据自行需求，进行拖动排序
- **标星置顶**：标星后项目将置顶显示，普通项目无法排在标星项目前
- **项目分组**：自定义项目分组，快速筛选项目

### 🎨 个性化主题
- **透明或磨砂窗口**：自行设置背景模式，磨砂效果下对深浅色背景做了特别调整。
- **多主题支持**：浅色/深色/3Z 三种主题
- **智能主题跟随**：自动匹配系统主题或当前屏幕主体颜色切换
- **高级自定义**：
  - 自定义背景图片
  - 背景磨砂效果强度调节
  - 自行选择使用全屏模式或窗口模式
  - 窗口模式下窗口大小可调节并记录
  - 呼出位置和呼出触发方式可自定义

| 自定义背景及磨砂 | 跟随系统主题切换深浅色主题 |
|-----|------|
![自定义背景](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/bg_set.gif)|![主题切换](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/sys_theme.gif)

| 全屏模式 | 调整窗口大小 |
|-----|------|
![自定义背景](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/fullScreen_show.gif)|![主题切换](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/resize_show.gif)


### ⚙️ 便捷设置
- **开机自启**：一次设置，永久自动运行
- **零配置使用**：下载即用，无需复杂流程安装

## 🖼️ 界面展示

### 多主题预览
| 效果展示 | theme |
|----------|----------|
| ![浅色主题](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/light_theme.png) | 浅色主题 |
| ![深色主题](https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/dark_theme.png) | 深色主题 |
| 
注意：本软件不自带桌面壁纸，请自行下载壁纸并设置背景。

## 🚀 快速开始

1. **下载软件**：请在右侧的发行版中获取最新版软件！
2. **运行程序**：下载easydesktop_installer_vX.X.X.exe后，双击运行点击安装即可使用。
3. **基本操作**：
   - 鼠标移至左下角呼出面板（默认情况下）
   - 点击打开项目，双击在资源管理器中查看项目
   - 右键菜单进行文件操作
   - 右上角设置按钮进行个性化配置
4. **设置自启**：设置中勾选"开机自启动"

## 构建程序
### STEP 1 安装依赖
使用uv进行依赖安装
```
pip install uv
uv sync
```
或直接使用requirements.txt安装依赖
```
pip install -r requirements.txt
```

### STEP 2 使用build.py进行构建
#### 构建程序包体
```
python build.py --build
```

#### 构建安装程序
``--setup``包含``--build``，即会先构建程序包体，再构建安装程序
```
python build.py --setup
```

## 🤝 贡献指南

我们欢迎各种形式的贡献！如果您想：
- 报告问题或建议新功能
- 提交代码改进
- 完善文档

欢迎提交 Pull Request！喵。


## 联系方式

- 欢迎加入用户QQ群：**[EasyDesktop](https://qm.qq.com/q/gs8eVn4OLC)**

<img src="https://raw.githubusercontent.com/vicent-yx/easyDesktop/refs/heads/main/README_RES/qrcode_1773930356930.jpg" style="width:50%;"></img>

---

**如果喜欢这个项目，请点个 Star 支持一下呀！** 

或者 [赞助作者](https://codevicent.xyz/give/)。