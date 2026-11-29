"""adapters — 各子项目算法插件 (懒加载, 每模块一个项目).

适配器模块在 import 时通过 @algorithm 装饰器注册到 default_registry;
重依赖 (ultralytics/torch 等) 在函数体内懒加载, import 失败仅降级单项.
"""
