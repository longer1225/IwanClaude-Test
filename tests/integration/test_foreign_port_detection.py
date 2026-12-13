"""IWA-31 回归：端口被别的程序占用时，必须报“被占用”而不是“already running”

功能：把“TCP 能连上就算 daemon 活着”的旧判据换成协议握手（core.ping），三态区分
      running（我们的 daemon）/ foreign（别的程序占着）/ down（没监听）。
设计：用阻塞 socket 监听器模拟两类占用者——只接受连接不回包的、回 HTTP 报文的（B 的现场）；
      真实 daemon 用 running_daemon 夹具。占用器跑在后台线程，避免与 asyncio 事件循环互相等待。
"""
from __future__ import annotations

import asyncio
import contextlib
import socket
import subprocess
import threading
from collections.abc import Iterator

import pytest

from iwan_claude.cli.commands.core import (
    PROBE_DOWN,
    PROBE_FOREIGN,
    PROBE_RUNNING,
    _probe_daemon,
    _running_pid,
    cmd_core_start,
    cmd_core_status,
)
from iwan_claude.core.config import IwanConfig


def _cfg(port: int) -> IwanConfig:
    cfg = IwanConfig()
    cfg.port = port
    return cfg


@contextlib.contextmanager
def _foreign_port(kind: str = "silent") -> Iterator[int]:
    """在后台线程里占住一个端口：silent=收下连接不回包；http=回一条 HTTP 报文"""
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    srv.listen(8)
    srv.settimeout(0.2)
    port = srv.getsockname()[1]
    conns: list[socket.socket] = []
    stop = threading.Event()

    def loop() -> None:
        while not stop.is_set():
            try:
                conn, _ = srv.accept()
            except TimeoutError:
                continue
            except OSError:
                break
            conns.append(conn)
            if kind == "http":
                try:
                    conn.recv(1024)
                    conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nhi")
                except OSError:
                    pass

    thread = threading.Thread(target=loop, daemon=True)
    thread.start()
    try:
        yield port
    finally:
        stop.set()
        with contextlib.suppress(OSError):
            srv.close()
        for c in conns:
            with contextlib.suppress(OSError):
                c.close()
        thread.join(timeout=2.0)


# 功能：端口没人监听 → down
# 设计：free_port 夹具给一个刚释放的端口，探测应立刻返回 down
def test_probe_down_for_closed_port(free_port: int) -> None:
    assert asyncio.run(_probe_daemon(_cfg(free_port), timeout=1.0)) == PROBE_DOWN


# 功能：端口被“只接受连接、不说话”的程序占着 → foreign（TC-FP03-01 的最小复现）
# 设计：旧实现只 connect 就判活，会误报 already running；新实现要等到协议超时
def test_probe_foreign_for_silent_listener() -> None:
    with _foreign_port("silent") as port:
        assert asyncio.run(_probe_daemon(_cfg(port), timeout=0.6)) == PROBE_FOREIGN


# 功能：端口上是普通 HTTP 服务（会回非 JSON 文本）→ foreign
# 设计：B 的现场就是自建 HTTP 服务占 7439，这类服务回 HTTP 报文而不是 JSON-RPC
def test_probe_foreign_for_http_like_listener() -> None:
    with _foreign_port("http") as port:
        assert asyncio.run(_probe_daemon(_cfg(port), timeout=2.0)) == PROBE_FOREIGN


# 功能：真实 daemon → running
# 设计：拿 conftest 的 running_daemon 夹具，确认协议探测对自家实例判对
def test_probe_running_for_real_daemon(
    running_daemon: subprocess.Popen[bytes], free_port: int
) -> None:
    assert asyncio.run(_probe_daemon(_cfg(free_port), timeout=3.0)) == PROBE_RUNNING


# 功能：端口被占时 core start 报错并以退出码 2 结束（不再谎报 already running）
# 设计：用 silent listener 占位，捕获 stderr 与 SystemExit.code
def test_core_start_reports_foreign_port(capsys: pytest.CaptureFixture[str]) -> None:
    with _foreign_port("silent") as port:
        with pytest.raises(SystemExit) as ei:
            cmd_core_start(_cfg(port))
    assert ei.value.code == 2
    err = capsys.readouterr().err
    assert "occupied by another program" in err
    assert "IWAN_PORT" in err


# 功能：core status 对“别的程序占着端口”给出专门提示
# 设计：断言输出既不是 running 也不是 not running，而是专用文案
def test_core_status_reports_foreign_port(capsys: pytest.CaptureFixture[str]) -> None:
    with _foreign_port("silent") as port:
        cmd_core_status(_cfg(port))
    out = capsys.readouterr().out
    assert "port occupied by another program" in out
    assert "running  (" not in out


# 功能：_running_pid 在“没有 pid 记录”时返回 None（保持原语义）
# 设计：防止本次改动顺手把 pid 读取逻辑改坏
def test_running_pid_none_without_record(
    free_port: int, tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("IWAN_PID_FILE", str(tmp_path / "no-such.pid"))

    assert _running_pid(_cfg(free_port)) is None
