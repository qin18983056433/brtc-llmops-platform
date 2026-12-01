"""Run trusted workflow code outside the API process with a hard timeout.

This is process isolation for reliability, not a security sandbox. Untrusted
multi-tenant code still needs a separately permissioned container/service.
"""
import json
import os
import subprocess
import sys
import tempfile

from internal.exception import FailException

BOOTSTRAP = r'''
import contextlib, json, sys
class Sink:
    def write(self, value): return len(value)
    def flush(self): pass
payload = json.load(sys.stdin)
namespace = {}
try:
    with contextlib.redirect_stdout(Sink()), contextlib.redirect_stderr(Sink()):
        exec(payload["code"], namespace)
        result = namespace["main"](*payload["args"], **payload["kwargs"])
    output = json.dumps({"result": result}, ensure_ascii=False)
    if len(output.encode("utf-8")) > 1048576:
        raise ValueError("代码输出超过 1MB")
except Exception as error:
    output = json.dumps({"error": type(error).__name__ + ": " + str(error)[:300]}, ensure_ascii=False)
sys.stdout.write(output)
'''


def run_code(code: str, args: tuple, kwargs: dict):
    payload = json.dumps({"code": code, "args": args, "kwargs": kwargs}, ensure_ascii=False)
    if len(payload.encode("utf-8")) > 1048576:
        raise FailException("代码与输入总大小不能超过 1MB")
    # Do not pass database/model/COS credentials to the workflow child process.
    child_env = {key: value for key, value in os.environ.items()
                 if key.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP"}}
    child_env["PYTHONIOENCODING"] = "utf-8"
    try:
        with tempfile.TemporaryDirectory(prefix="llmops-code-") as directory:
            result = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", BOOTSTRAP], input=payload,
                                    text=True, encoding="utf-8", capture_output=True, cwd=directory,
                                    env=child_env, timeout=float(os.getenv("WORKFLOW_CODE_TIMEOUT", "5")))
        if result.returncode:
            raise FailException("代码子进程异常退出")
        output = json.loads(result.stdout)
        if "error" in output:
            raise FailException(f"Python代码执行出错: {output['error']}")
        return output["result"]
    except subprocess.TimeoutExpired as error:
        raise FailException("Python代码执行超时") from error
