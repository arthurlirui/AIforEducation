"""store — SQLite 持久化 (plans / tasks / steps / artifacts 索引 / 缓存).

实现说明: 设计稿写 SQLModel, 实现采用 stdlib sqlite3 + 显式锁 —— 零额外依赖,
线程语义清晰 (执行器线程 + API 线程并发写), 对研究工具足够.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

_SCHEMA = """
CREATE TABLE IF NOT EXISTS plans(
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    spec_json TEXT NOT NULL,
    status TEXT NOT NULL,
    approvals_json TEXT,
    replan_of TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT
);
CREATE TABLE IF NOT EXISTS tasks(
    id TEXT PRIMARY KEY,
    plan_id TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    error TEXT
);
CREATE TABLE IF NOT EXISTS steps(
    task_id TEXT NOT NULL,
    key TEXT NOT NULL,
    kind TEXT NOT NULL,
    target TEXT,
    status TEXT NOT NULL,
    error TEXT,
    output_json TEXT,
    params_json TEXT,
    started_at TEXT,
    finished_at TEXT,
    PRIMARY KEY(task_id, key)
);
CREATE TABLE IF NOT EXISTS artifacts(
    id TEXT PRIMARY KEY,
    media_type TEXT NOT NULL,
    title TEXT NOT NULL,
    size INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    created_by_task TEXT
);
CREATE TABLE IF NOT EXISTS cache(
    key TEXT PRIMARY KEY,
    outputs_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_tasks_plan ON tasks(plan_id);
CREATE INDEX IF NOT EXISTS idx_steps_task ON steps(task_id);
CREATE INDEX IF NOT EXISTS idx_artifacts_task ON artifacts(created_by_task);
"""


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


class Store:
    """线程安全的 SQLite 存储; 所有公开方法可在任意线程调用."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            # M1 (2026-12-04): WAL 提高读写并发并显著降低 database is
            # locked 概率; busy_timeout 兜底偶发锁竞争. 注: 平台仍以
            # 单进程为约束 (README 声明), 多 worker 部署不受支持.
            try:
                self._conn.execute("PRAGMA journal_mode=WAL")
            except sqlite3.OperationalError:
                pass  # 个别文件系统 (网络盘) 不支持 WAL
            self._conn.execute("PRAGMA busy_timeout=5000")
            self._conn.executescript(_SCHEMA)
            self._migrate()
            self._conn.commit()

    def _migrate(self) -> None:
        """轻量列迁移 (2026-12-04, H1): steps.params_json 存储执行期
        已解析 ($ref 替换后) 的参数, 供 crystallizer 推断技能 schema.
        旧库 ALTER 补列; 新库由 _SCHEMA 建表时即包含.
        """
        cols = {r["name"] for r in
                self._conn.execute("PRAGMA table_info(steps)")}
        if "params_json" not in cols:
            self._conn.execute("ALTER TABLE steps ADD COLUMN params_json TEXT")

    # ------------------------------------------------------------------ plans
    def save_plan(self, plan_id: str, session_id: str, spec: dict,
                  status: str, replan_of: str | None = None) -> None:
        with self._lock:
            # L3 (2026-12-04): 普通 INSERT — 旧 OR REPLACE 在极端 id 碰撞
            # 时会静默覆盖旧计划; plan_id 总是新生成, 碰撞应当显式报错
            self._conn.execute(
                "INSERT INTO plans(id,session_id,spec_json,status,"
                "approvals_json,replan_of,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?)",
                (plan_id, session_id, json.dumps(spec, ensure_ascii=False),
                 status, None, replan_of, now_iso(), now_iso()))
            self._conn.commit()

    def get_plan(self, plan_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM plans WHERE id=?", (plan_id,)).fetchone()
        return dict(row) if row else None

    def set_plan_status(self, plan_id: str, status: str,
                        approvals: dict | None = None) -> None:
        with self._lock:
            apj = (json.dumps(approvals, ensure_ascii=False)
                   if approvals is not None else None)
            if approvals is not None:
                self._conn.execute(
                    "UPDATE plans SET status=?, approvals_json=?, updated_at=? "
                    "WHERE id=?", (status, apj, now_iso(), plan_id))
            else:
                self._conn.execute(
                    "UPDATE plans SET status=?, updated_at=? WHERE id=?",
                    (status, now_iso(), plan_id))
            self._conn.commit()

    def list_plans(self, session_id: str | None = None,
                   limit: int = 50) -> list[dict]:
        q = "SELECT * FROM plans"
        args: list[Any] = []
        if session_id:
            q += " WHERE session_id=?"
            args.append(session_id)
        q += " ORDER BY created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._conn.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ tasks
    def create_task(self, task_id: str, plan_id: str) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT INTO tasks(id,plan_id,status,created_at) "
                "VALUES(?,?,?,?)", (task_id, plan_id, "queued", now_iso()))
            self._conn.commit()

    def get_task(self, task_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None

    def set_task_status(self, task_id: str, status: str,
                        error: str | None = None) -> None:
        sets = ["status=?"]
        args: list[Any] = [status]
        if status == "running":
            sets.append("started_at=?")
            args.append(now_iso())
        if status in ("succeeded", "failed", "cancelled"):
            sets.append("finished_at=?")
            args.append(now_iso())
        if error is not None:
            sets.append("error=?")
            args.append(error)
        args.append(task_id)
        with self._lock:
            self._conn.execute(
                f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", args)
            self._conn.commit()

    def list_tasks(self, status: str | None = None,
                   limit: int = 100) -> list[dict]:
        q = "SELECT * FROM tasks"
        args: list[Any] = []
        if status:
            q += " WHERE status=?"
            args.append(status)
        q += " ORDER BY created_at DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            rows = self._conn.execute(q, args).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ steps
    def _upsert_step(self, task_id: str, key: str, kind: str,
                     target: str | None, status: str,
                     error: str | None, output_json: str | None,
                     started: bool, finished: bool) -> None:
        with self._lock:
            row = self._conn.execute(
                "SELECT 1 FROM steps WHERE task_id=? AND key=?",
                (task_id, key)).fetchone()
            if row is None:
                # kind=None → set_step 语义: 首写行由 init_step 先建,
                # 竞态兜底时 kind 置空 (M1: 读取并入同一把锁, 消除
                # 旧实现 SELECT 与 UPSERT 之间的窗口)
                k, t = (kind, target) if kind is not None else ("", None)
                self._conn.execute(
                    "INSERT INTO steps(task_id,key,kind,target,status,error,"
                    "output_json,started_at,finished_at) "
                    "VALUES(?,?,?,?,?,?,?,?,?)",
                    (task_id, key, k, t, status, error, output_json,
                     now_iso() if started else None,
                     now_iso() if finished else None))
            else:
                sets = ["status=?", "error=?"]
                args: list[Any] = [status, error]
                if output_json is not None:
                    sets.append("output_json=?")
                    args.append(output_json)
                if started:
                    sets.append("started_at=?")
                    args.append(now_iso())
                if finished:
                    sets.append("finished_at=?")
                    args.append(now_iso())
                args += [task_id, key]
                self._conn.execute(
                    f"UPDATE steps SET {', '.join(sets)} "
                    "WHERE task_id=? AND key=?", args)
            self._conn.commit()

    def set_step(self, task_id: str, key: str, status: str,
                 error: str | None = None, output: dict | None = None,
                 started: bool = False, finished: bool = False) -> None:
        """按执行阶段更新步骤 (kind/target 在首次写入时给出)."""
        self._upsert_step(task_id, key, None, None, status, error,
                          json.dumps(output, ensure_ascii=False)
                          if output is not None else None,
                          started, finished)

    def init_step(self, task_id: str, key: str, kind: str,
                  target: str | None) -> None:
        self._upsert_step(task_id, key, kind, target, "queued",
                          None, None, False, False)

    def set_step_params(self, task_id: str, key: str, params: dict) -> None:
        """持久化步骤执行期的已解析参数 ($ref 替换后).

        H1 修复 (2026-12-04): crystallizer 推断技能 schema 必须基于
        解析后的实际值 — plan spec 里的原始 params 仍含 "$s1.result"
        占位符, 据此推断会把工件参数漏出 inputs, 沉淀出的技能必崩.
        """
        with self._lock:
            self._conn.execute(
                "UPDATE steps SET params_json=? WHERE task_id=? AND key=?",
                (json.dumps(params, ensure_ascii=False, default=str),
                 task_id, key))
            self._conn.commit()

    def get_steps(self, task_id: str) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM steps WHERE task_id=? ORDER BY rowid",
                (task_id,)).fetchall()
        return [dict(r) for r in rows]

    def get_steps_for_tasks(self, task_ids: list[str]) -> dict[str, list[dict]]:
        """批量查询多任务的步骤 (M12: list_tasks 的 N+1 修复).

        tasks 列表端点旧实现每任务单独 get_steps, N 任务 = N+1 次查询;
        单条 IN 查询后按 task_id 分组返回.
        """
        if not task_ids:
            return {}
        out: dict[str, list[dict]] = {tid: [] for tid in task_ids}
        with self._lock:
            marks = ",".join("?" * len(task_ids))
            rows = self._conn.execute(
                f"SELECT * FROM steps WHERE task_id IN ({marks}) "
                "ORDER BY rowid", task_ids).fetchall()
        for r in rows:
            out.setdefault(r["task_id"], []).append(dict(r))
        return out

    # ------------------------------------------------------------- artifacts
    def register_artifact(self, sha: str, media_type: str, title: str,
                          size: int, task_id: str | None) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR IGNORE INTO artifacts(id,media_type,title,size,"
                "created_at,created_by_task) VALUES(?,?,?,?,?,?)",
                (sha, media_type, title, size, now_iso(), task_id))
            self._conn.commit()

    def get_artifact(self, sha: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM artifacts WHERE id=?", (sha,)).fetchone()
        return dict(row) if row else None

    def list_artifacts(self, limit: int = 100, offset: int = 0) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM artifacts ORDER BY created_at DESC, id "
                "LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------ cache
    def cache_get(self, key: str) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT outputs_json FROM cache WHERE key=?", (key,)).fetchone()
        return json.loads(row["outputs_json"]) if row else None

    def cache_put(self, key: str, outputs: dict) -> None:
        with self._lock:
            self._conn.execute(
                "INSERT OR REPLACE INTO cache(key,outputs_json,created_at) "
                "VALUES(?,?,?)", (key, json.dumps(outputs), now_iso()))
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()
