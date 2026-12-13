"""IWA-35 回归：get_config() 读临时 .env 后，不得把 IWAN_* 泄漏给同会话后续用例

功能：钉住 tests/conftest.py 的 `_restore_iwan_env` autouse 夹具——它负责在每个用例后恢复 IWAN_*。
设计：两个用例按文件名顺序执行：第一个故意把合成值写进 os.environ（模拟 load_dotenv 的效果），
      第二个断言它已被清掉。若夹具失效，第二个用例会读到合成值而失败。
"""
from __future__ import annotations

import os


# 功能：模拟“某个用例把 .env 的键写进进程环境”
# 设计：直接写 os.environ，等价于 load_dotenv 的副作用
def test_01_simulates_dotenv_leak() -> None:
    os.environ["IWAN_PORT"] = "9999"
    os.environ["IWAN_TEST_LEAK_MARKER"] = "1"

    assert os.environ["IWAN_PORT"] == "9999"


# 功能：下一个用例必须看不到上一个用例写进去的 IWAN_*
# 设计：这是夹具的核心承诺；失败说明测试隔离被破坏（A 在 TC-DOC-14 附注里观察到过）
def test_02_leaked_iwan_env_is_restored() -> None:
    assert "IWAN_TEST_LEAK_MARKER" not in os.environ
    assert os.environ.get("IWAN_PORT") != "9999"
