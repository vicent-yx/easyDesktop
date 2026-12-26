# -*- coding: utf-8 -*-
"""
appAction 私有模块的统一入口。

appAction 不会提交到公开仓库，其他人拉取代码后直接 import 会报错。
本模块负责尝试导入 appAction；导入失败时提供同名的空实现，
使调用方的函数调用变为什么也不做，而不影响程序其他功能。

对外暴露：
    bugs_report  - 错误上报函数
    report       - 错误上报模块（含 bugs_report / window 等属性）
    app_action   - 后台任务模块（含 main）
"""

# 错误上报函数
try:
    from .appAction.report import bugs_report
except Exception:
    def bugs_report(*args, **kwargs):
        pass

# 错误上报模块对象（调用方可能会设置 report.window）
try:
    from .appAction import report
except Exception:
    class _NoOpReport:
        window = None

        def bugs_report(self, *args, **kwargs):
            pass

        def cvApi(self, path):
            return ""

        def startReport(self, *args, **kwargs):
            pass

    report = _NoOpReport()

# 后台任务模块对象
try:
    from .appAction import app_action
except Exception:
    class _NoOpAppAction:
        def main(self, *args, **kwargs):
            pass

    app_action = _NoOpAppAction()
