"""项目元数据 (中英双语) 与 Artilus 商业化数据。

- projects.json / papers.json / artilus.json: 站点与展厅策展内容 (schema 加载即校验)
- market.json: 三维展厅 8 个可租展位的坐标、朝向、尺寸与日租金
- scan.json: 高清扫描观察展的 7 件展品、21 个细节热点与艺术教育卡片
  (由 scripts/artilus/build_scan_assets.py 基于公开数字图像生成)
- platform.db / uploads/: 运行时 SQLite 与用户上传 (gitignored, 可用
  PORTAL_DB_PATH / PORTAL_UPLOAD_DIR 覆盖; 支付为沙盒模拟, 不连接真实支付机构)
"""
